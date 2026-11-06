#!/usr/bin/env python3
"""点击后参数为何不变：查 toggleState / costumeToggle 两条路径各自的实际效果。"""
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
PREF = os.path.join(ROOT, '.diag', 'twopath')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10068)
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
                    return '__EXC:' + str(det.get('description') or '')[:150]
                return r.get('result', {}).get('value')
        return None

    for _ in range(60):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(4)

    print('=' * 88)
    print(f'两条路径的效果（{a.model}）')
    print('=' * 88)

    # 坐标
    v = ev("""(()=>{
      const bs=(window.__l2CostumeBoxes?window.__l2CostumeBoxes():[])||[];
      const b=bs.find(o=>o.id==='ShoseOff');
      if(!b) return JSON.stringify({no:1});
      const m=window.__l2ModelRef(); const im=m.internalModel;
      const ppu=im.pixelsPerUnit||1;
      const cux2=im.width/ppu, cuy2=im.height/ppu;
      const g=m.toGlobal(new PIXI.Point(((b.box.x0+b.box.x1)/2+cux2/2)*ppu,
                                        (cuy2/2-(b.box.y0+b.box.y1)/2)*ppu));
      const wr=document.getElementById('l2wrap').getBoundingClientRect();
      return JSON.stringify({cx:wr.left+g.x, cy:wr.top+g.y});
    })()""", 30)
    try:
        j = json.loads(v) if isinstance(v, str) else {}
        cx, cy = j.get('cx'), j.get('cy')
    except Exception:
        cx = cy = None
    print(f'\n  坐标: {cx}, {cy}')

    def snap():
        r = ev("""(()=>{
          const m=window.__l2ModelRef(); const c=m.internalModel.coreModel;
          const o={};
          for(const pn of ['ShoseOff','Param352']){ const i=c.getParameterIndex(pn);
            o[pn]= i>=0? +c.getParameterValueByIndex(i):null; }
          return JSON.stringify(o);
        })()""", 20)
        try:
            return json.loads(r) if isinstance(r, str) else {}
        except Exception:
            return {}

    print(f'\n【A】直接调 __costumeToggle（验证 costumeToggle 路径本身）')
    s0 = snap()
    r = ev("(()=>{ try{ return JSON.stringify({ok: window.__costumeToggle? window.__costumeToggle('ShoseOff'):'no exit'}); }catch(e){ return JSON.stringify({err:''+e}); } })()", 25)
    print(f'  调用: {r}')
    time.sleep(1.5)
    s1 = snap()
    print(f'  {s0} → {s1}')

    print(f'\n【B】直接真实点击（走 onUp，会先进 stateFind）')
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
    s2 = snap()
    print(f'  {s1} → {s2}')

    print('\n' + '=' * 88)
    print('【判读】')
    print('=' * 88)
    print(f'  A: costumeToggle 是否生效: {"✅" if s1.get("ShoseOff") != s0.get("ShoseOff") else "❌"}')
    print(f'  B: 真实点击是否生效:        {"✅" if s2.get("ShoseOff") != s1.get("ShoseOff") else "❌"}')
    print()
    print('  ⇒ 若 A 生效 B 不生效 ⇒ 真实点击被 `stateFind` 截走（走 toggleState）')
    print('     但 toggleState 也切同一个参数 ⇒ 应当也生效 ⇒ 需查 toggleState 的 pins 冲突')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

#!/usr/bin/env python3
"""验证假设：`_costumeOwned=true` 但 pins 为空 ⇒ `stateApply` 走 P_COSTUME 分支却拿不到值 ⇒ 什么都不写。

## 推断链
```
costumeToggle(id)         → t._costumeOwned=true, t._tw=null, pins[id]=from
……
toggleState(t)            ← 真实点击走这条
  t._costumeOwned=false   ← 它**确实**会清
  delete pins[t.id]       ← 也清了
  t._tw={...}             ← 设了渐变
⇒ 之后 stateApply 应走 _tw 分支（P_SMOOTH）→ 应当能写入
```
若实测不写入 ⇒ 说明 `_costumeOwned` 没被清（或清了又被别处置真）。

## 本脚本
点之前先**清空所有状态**（`_costumeOwned=false`、`pins` 清空），再点，观察。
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
PREF = os.path.join(ROOT, '.diag', 'own')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10086)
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
    print(f'_costumeOwned 与 pins 的一致性（{a.model}）')
    print('=' * 88)

    # 先彻底清一遍（模拟「用户从没点过装扮面板」的干净状态）
    ev("""(()=>{
      try{
        const G=window.__l2StogsOf?window.__l2StogsOf('ougen_8'):null;
      }catch(e){}
      window.__costumePinsByModel=Object.create(null);
      return 1;
    })()""", 20)

    print(f'\n【① 干净状态下的 pins】')
    print(f'  {ev("(()=>JSON.stringify((window.__costumePinsByModel||{})[\"ougen_8\"]||null))()", 20)}')

    def snap():
        r = ev("""(()=>{
          const m=window.__l2ModelRef(); const c=m.internalModel.coreModel;
          const i=c.getParameterIndex('ShoseOff');
          const d=window.__l2TwDbg?window.__l2TwDbg('ShoseOff'):null;
          return JSON.stringify({v:+c.getParameterValueByIndex(i),
            own:d?d.hasTw:null, on:d?d._on:null});
        })()""", 20)
        print(f'  {r}')
        return r

    print(f'\n【② 真实点击（pins 已清空）】')
    v = ev("""(()=>{
      const bs=(window.__l2CostumeBoxes?window.__l2CostumeBoxes():[])||[];
      const b=bs.find(o=>o.id==='ShoseOff');
      if(!b) return null;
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
    for i in range(5):
        time.sleep(0.25)
        snap()

    print('\n' + '=' * 88)
    print('【判读】')
    print('=' * 88)
    print('  · 若 pins 清空后点击能生效 ⇒ 之前「点不动」是 `_costumeOwned=true` + pins 空 的组合')
    print('  · 若仍不生效 ⇒ stateApply 的 _tw 分支本身没写进 core')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

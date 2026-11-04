#!/usr/bin/env python3
"""现在几何已按真源修正（每热区 1 个标记件），查该点到底命中谁、为什么到不了 toggle。"""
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
PREF = os.path.join(ROOT, '.diag', 'why')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--id', default='ShoseOff')
    ap.add_argument('--port', type=int, default=10062)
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
    print(f'为什么到不了 toggle（{a.model} / {a.id}）')
    print('=' * 88)

    # 取该热区盒中心（V 空间 → 屏幕）
    v = ev(f"""(()=>{{
      const bs=(window.__l2CostumeBoxes?window.__l2CostumeBoxes():[])||[];
      const b=bs.find(o=>o.id==='{a.id}');
      if(!b) return JSON.stringify({{no:'没有该热区'}});
      const m=window.__l2ModelRef(); const im=m.internalModel;
      const ppu=im.pixelsPerUnit||1;
      const cux2=im.width/ppu, cuy2=im.height/ppu;
      const g=m.toGlobal(new PIXI.Point(((b.box.x0+b.box.x1)/2+cux2/2)*ppu,
                                        (cuy2/2-(b.box.y0+b.box.y1)/2)*ppu));
      const wr=document.getElementById('l2wrap').getBoundingClientRect();
      const cx=wr.left+g.x, cy=wr.top+g.y;
      const hit=window.__costumeHit? window.__costumeHit(cx,cy):null;
      const areas=window.__l2LocalHitAll? window.__l2LocalHitAll(cx,cy):null;
      return JSON.stringify({{cx, cy, box:b.box, nVis:b.nVis, prio:b.prio,
        hitId: hit? (hit.id||hit) : null,
        localN: areas? areas.length : null,
        localNames: areas? areas.map(o=>o.name).slice(0,6) : null,
        localAreas: areas? areas.map(o=>+(o.area||0).toFixed(2)).slice(0,6) : null}});
    }})()""", 40)
    print(f'\n【该点】\n  {str(v)[:600]}')

    print('\n' + '=' * 88)
    print('【判读】')
    print('=' * 88)
    try:
        j = json.loads(v) if isinstance(v, str) else {}
    except Exception:
        j = {}
    print(f'  热区 {a.id}: nVis={j.get("nVis")} prio={j.get("prio")}')
    print(f'  该点 __costumeHit → {j.get("hitId")}')
    print(f'  该点判定区: {j.get("localNames")} 面积 {j.get("localAreas")}')
    print()
    if j.get('hitId') == a.id:
        print('  ⇒ 命中正确 ⇒ 问题在 `onUp` 的面积裁决（`cArea<=aMin`）把点击让给了判定区')
    elif j.get('nVis') == 0:
        print('  ⇒ **该热区此刻 nVis=0（标记件不可见）⇒ `hidden` 判据会直接让位给判定区**')
        print('     这就是"点不动"的原因：真源标记件在待机态是隐藏的，只在对应姿态显示')
    else:
        print('  ⇒ 命中给别的热区了')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

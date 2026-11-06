#!/python
"""只读验证：idle9 下真实点击 TouchDrag17 的屏幕位置 → ShoseOff 是否变化。

## 坐标公式（页面自己的 toS，必须含 scale 与 x/y）
```
screen_x = r.left + mdl.x + (V.x + cux/2)*ppu*mdl.scale.x
screen_y = r.top  + mdl.y + (cuy/2 - V.y)*ppu*mdl.scale.x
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

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PREF = os.path.join(ROOT, '.diag', 'fixc')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--pose', default='idle9')
    ap.add_argument('--port', type=int, default=10160)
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
                    det = (r['exceptionDetails'] or {}).get('exception') or {}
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
    print(f'真实点击验证：{a.pose} 下 TouchDrag17 → ShoseOff（{a.model}）')
    print('=' * 94)

    ev("(()=>{ try{ window.__l2play(%s); }catch(e){} return 1; })()" % json.dumps(a.pose), 30)
    time.sleep(3.0)

    def locate():
        return ev("""(()=>{
          const m=window.__l2ModelRef(); const im=m.internalModel;
          const wrap=document.getElementById('l2wrap');
          const ppu=im.pixelsPerUnit||1;
          const cux=im.width/ppu, cuy=im.height/ppu;
          const s=m.scale? m.scale.x:1; const mx=m.x||0, my=m.y||0;
          const r=wrap.getBoundingClientRect();
          const bs=(window.__l2CostumeBoxes?window.__l2CostumeBoxes():[])||[];
          const b=bs.find(o=>o.id==='ShoseOff');
          if(!b) return JSON.stringify({no:'热区缺失'});
          const Vx=(b.box.x0+b.box.x1)/2, Vy=(b.box.y0+b.box.y1)/2;
          const cx=r.left+mx+(Vx+cux/2)*ppu*s;
          const cy=r.top +my+(cuy/2-Vy)*ppu*s;
          const inWrap = cx>=r.left && cx<=r.right && cy>=r.top && cy<=r.bottom;
          const h=window.__costumeHit? window.__costumeHit(cx,cy):null;
          return JSON.stringify({Vx:+Vx.toFixed(2), Vy:+Vy.toFixed(2),
            cx:+cx.toFixed(0), cy:+cy.toFixed(0), inWrap,
            hit: h? (h.id||h):null});
        })()""", 30)

    print(f'\n【① 定位】')
    v = locate()
    print(f'  {v}')
    try:
        j = json.loads(v) if isinstance(v, str) else {}
        cx, cy = j.get('cx'), j.get('cy')
    except Exception:
        cx = cy = None
    if cx is None:
        print('✗ 无坐标')
        ws.close()
        return 1

    def readv():
        return ev("""(()=>{
          const c=window.__l2ModelRef().internalModel.coreModel;
          const ix=c.getParameterIndex('ShoseOff');
          return JSON.stringify({v:+c.getParameterValueByIndex(ix)});
        })()""", 25)

    def click(x, y):
        return ev("""(()=>{
          const wrap=document.getElementById('l2wrap');
          const mk=(tp)=>new PointerEvent(tp, {bubbles:true,cancelable:true,
            clientX:%d, clientY:%d, pointerId:1, pointerType:'mouse',
            button:0, buttons:(tp==='pointerup'?0:1)});
          wrap.dispatchEvent(mk('pointerdown'));
          try{ window.dispatchEvent(new PointerEvent('pointerup', {bubbles:true,
            clientX:%d, clientY:%d, pointerId:1, button:0})); }catch(e){}
          return 1;
        })()""" % (x, y, x, y), 30)

    print(f'\n【② 点击前】{readv()}')
    click(cx, cy)
    for i in range(5):
        time.sleep(0.35)
        print(f'  +{(i+1)*350}ms: {readv()}')

    print(f'\n【③ 再点一次（应回原态）】')
    v2 = locate()
    try:
        j2 = json.loads(v2) if isinstance(v2, str) else {}
        cx2, cy2 = j2.get('cx'), j2.get('cy')
    except Exception:
        cx2, cy2 = cx, cy
    click(cx2, cy2)
    for i in range(4):
        time.sleep(0.35)
        print(f'  +{(i+1)*350}ms: {readv()}')

    print(f'\n【④ 阴性对照：点旁边 90px】')
    before = readv()
    click(cx + 90, cy)
    time.sleep(1.0)
    print(f'  点旁后: {readv()}')

    print('\n' + '=' * 94)
    print('【判读】')
    print('=' * 94)
    print('  · ② ShoseOff 0→1 ⇒ **TouchDrag17 已可点**')
    print('  · ③ 再点回 0 ⇒ 双向正常')
    print('  · ④ 阴性对照不变 ⇒ 不是误触发')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if '__main__' == __name__:
    sys.exit(main())

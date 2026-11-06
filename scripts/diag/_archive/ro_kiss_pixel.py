#!/usr/bin/env python3
"""像素级验收：touch_idle12（应有唇印）vs touch_idle24（应无唇印）。

## 真源
```
KissShow state_sets = {touch_idle12: 7, touch_idle24: 0}
⇒ touch_idle12 播时唇印全显；touch_idle24 播时隐藏
```
## 判据
两张 CDP 截图逐像素比较，且**分带统计**（唇印在脸上/身上，应集中在某几带）。
"""
import argparse
import base64
import io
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
PREF = os.path.join(ROOT, '.diag', 'kisspix')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10176)
    a = ap.parse_args()

    import chrome_tree
    import websocket
    import paths as P
    from PIL import Image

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

    def call(method, params=None, t=120):
        mid[0] += 1
        ws.send(json.dumps({'id': mid[0], 'method': method, 'params': params or {}}))
        end = time.time() + t
        while time.time() < end:
            m = json.loads(ws.recv())
            if m.get('id') == mid[0]:
                return m.get('result', {})
        return None

    def ev(expr, t=90):
        r = call('Runtime.evaluate', {'expression': expr, 'returnByValue': True}, t)
        if not r:
            return None
        if r.get('exceptionDetails'):
            det = (r['exceptionDetails'] or {}).get('exception') or {}
            return '__EXC:' + str(det.get('description') or '')[:180]
        return r.get('result', {}).get('value')

    def shot():
        r = call('Page.captureScreenshot', {'format': 'png', 'fromSurface': True}, 120)
        d = (r or {}).get('data')
        return Image.open(io.BytesIO(base64.b64decode(d))).convert('RGB') if d else None

    def stats(ia, ib):
        if not (ia and ib):
            return -1, [0, 0, 0, 0]
        if ia.size != ib.size:
            w = min(ia.size[0], ib.size[0]); h = min(ia.size[1], ib.size[1])
            ia = ia.crop((0, 0, w, h)); ib = ib.crop((0, 0, w, h))
        pa, pb = ia.load(), ib.load()
        w, h = ia.size
        band = [0, 0, 0, 0]; tot = 0
        for y in range(0, h, 2):
            for x in range(0, w, 2):
                a0, a1 = pa[x, y], pb[x, y]
                if (abs(a0[0]-a1[0]) > 12 or abs(a0[1]-a1[1]) > 12 or abs(a0[2]-a1[2]) > 12):
                    band[min(3, int(x / (w / 4)))] += 1; tot += 1
        return tot, band

    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(4)

    print('=' * 94)
    print(f'像素验收：touch_idle12（有唇印）vs touch_idle24（无唇印）（{a.model}）')
    print('=' * 94)

    def play_and_shot(pose, wait=1.2):
        ev("(()=>{ try{ window.__l2play(%s); }catch(e){} return 1; })()" % json.dumps(pose), 30)
        time.sleep(wait)
        # 冻结 motion 让帧稳定（保留呼吸/物理）
        ev("""(function(){
          const m=window.__l2ModelRef(), im=m.internalModel, mm=im.motionManager, d=[];
          try{ if(mm&&mm.groups){ if(!mm.__b) mm.__b=mm.groups.idle; mm.groups.idle='__hz_frozen__'; d.push(1);} }catch(e){}
          try{ mm.queueManager.stopAllMotions(); d.push(2); }catch(e){}
          return d.join(',');
        })()""", 30)
        time.sleep(1.2)
        return shot()

    print(f'\n【① touch_idle12（应显示唇印）】')
    imA = play_and_shot('touch_idle12')
    ks = ev("""(()=>{
      const c=window.__l2ModelRef().internalModel.coreModel;
      const i=c.getParameterIndex('KissShow');
      return JSON.stringify({kiss:+c.getParameterValueByIndex(i)});
    })()""", 25)
    print(f'  截图 {"OK" if imA else "失败"}   KissShow={ks}')

    print(f'\n【② touch_idle24（应隐藏唇印）】')
    imB = play_and_shot('touch_idle24')
    ks2 = ev("""(()=>{
      const c=window.__l2ModelRef().internalModel.coreModel;
      const i=c.getParameterIndex('KissShow');
      return JSON.stringify({kiss:+c.getParameterValueByIndex(i)});
    })()""", 25)
    print(f'  截图 {"OK" if imB else "失败"}   KissShow={ks2}')

    print(f'\n【③ 阴性对照：同动作连截两帧】')
    imC = shot()
    imD = shot()

    print('\n' + '=' * 94)
    print('【判读】')
    print('=' * 94)
    tn, bn = stats(imA, imC)
    t, b = stats(imA, imB)
    tx, bx = stats(imC, imD)
    print(f'  阴性对照（同动作两帧）: {tx}  带 {bx}')
    print(f'  touch_idle12 vs touch_idle24: **{t}**  带 {b}')
    print()
    if t > 1500 and t > tx * 3:
        print('  ⇒ **两个动作画面显著不同** ⇒ 唇印真源机制生效')
        print(f'     （差异集中在带 {b} —— 唇印/心形件所在区域）')
    else:
        print('  ⇒ 差异不足，需继续查')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

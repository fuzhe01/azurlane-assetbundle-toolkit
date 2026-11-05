#!/usr/bin/env python3
"""任务1 最终版：走**产品入口**（`__costumeToggle`）切档，逐档截图像素比较。

## 为什么必须走产品入口
实测（`probe_write_mechanism.py`）：
```
写 setParameterValueById(ShoseOff,1)  → 立即读 1 ✅
写 _savedParameters[48]=1             → 立即读 1 ✅
下一帧 → cur=0  saved48=0 ❌        ← **被 saveParameters() 重写**
```
真实运行时顺序（§239 已证）：
```
beforeMotionUpdate → motion 曲线 → **saveParameters()(快照)** → …(expression/physics…)
→ beforeModelUpdate(产品 stateApply) → model.update() → loadParameters()(复原)
```
**⇒ 外部任何时刻写都会被下一帧的 `saveParameters()` 覆盖。**
**⇒ 唯一可靠切档方式 = 产品入口（`__costumeToggle` → `costumePins` → `stateApply` 每帧重申）。**

## 判据
`__costumeToggle('ShoseOff')` 切两次（1→0→1），每次截图，
用**阴性对照**（同态两次）扣除 idle 噪声，看左右两侧是否都变。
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
PREF = os.path.join(ROOT, '.diag', 't2prod')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10120)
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

    def ev(expr, t=60):
        r = call('Runtime.evaluate', {'expression': expr, 'returnByValue': True}, t)
        if not r:
            return None
        if r.get('exceptionDetails'):
            det = r['exceptionDetails'].get('exception') or {}
            return '__EXC:' + str(det.get('description') or '')[:150]
        return r.get('result', {}).get('value')

    def shot():
        r = call('Page.captureScreenshot', {'format': 'png', 'fromSurface': True}, 120)
        d = (r or {}).get('data')
        return Image.open(io.BytesIO(base64.b64decode(d))).convert('RGB') if d else None

    def stats(ia, ib):
        if not (ia and ib) or ia.size != ib.size:
            return -1, [0, 0, 0, 0]
        pa, pb = ia.load(), ib.load()
        w, h = ia.size
        band = [0, 0, 0, 0]
        tot = 0
        for y in range(0, h, 2):
            for x in range(0, w, 2):
                a0, a1 = pa[x, y], pb[x, y]
                if (abs(a0[0] - a1[0]) > 12 or abs(a0[1] - a1[1]) > 12
                        or abs(a0[2] - a1[2]) > 12):
                    band[min(3, int(x / (w / 4)))] += 1
                    tot += 1
        return tot, band

    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(4)

    print('=' * 92)
    print(f'任务1：产品入口切 ShoseOff，左右是否都变（{a.model}）')
    print('=' * 92)

    def cur():
        return ev("""(()=>{
          const c=window.__l2ModelRef().internalModel.coreModel;
          return JSON.stringify({ShoseOff:+c.getParameterValueByIndex(c.getParameterIndex('ShoseOff')),
            Param352:+c.getParameterValueByIndex(c.getParameterIndex('Param352'))});
        })()""", 25)

    print(f'\n  初始: {cur()}')

    print(f'\n【① 阴性对照：不切，等 2.5 秒再截】')
    imA = shot()
    time.sleep(2.5)
    imB = shot()
    tn, bn = stats(imA, imB)
    print(f'  噪声 {tn}  带 {bn}')

    print(f'\n【② __costumeToggle 切一次】')
    r = ev("(()=>{ try{ return JSON.stringify({ok:window.__costumeToggle('ShoseOff')}); }catch(e){ return JSON.stringify({err:''+e}); } })()", 25)
    print(f'  调用: {r}')
    time.sleep(2.5)
    print(f'  读回: {cur()}')
    imC = shot()

    print(f'\n【③ 再切一次（应回原态）】')
    ev("(()=>{ try{ window.__costumeToggle('ShoseOff'); }catch(e){} return 1; })()", 25)
    time.sleep(2.5)
    print(f'  读回: {cur()}')
    imD = shot()

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    t1, b1 = stats(imB, imC)
    t2, b2 = stats(imC, imD)
    print(f'  切一次（对照→C）: 变化 {t1}  带 {b1}   净 {[max(0, b1[i]-bn[i]) for i in range(4)]}')
    print(f'  切两次（C→D）    : 变化 {t2}  带 {b2}')
    print()
    net1 = [max(0, b1[i] - bn[i]) for i in range(4)]
    left = net1[0] + net1[1]
    right = net1[2] + net1[3]
    print(f'  扣除本底：左 {left} / 右 {right}')
    print()
    if left > 0 and right > 0:
        print('  ⇒ **一个参数同时改变左右两侧** ⇒ 真源机制就是「一参数控两鞋」')
        print('  ⇒ 因此不需要 COSTUME_LINK，删除是正确的（用户要求）')
    elif left == 0 and right == 0:
        print('  ⇒ 切档没生效，需查 __costumeToggle 路径')
    else:
        print('  ⇒ 只变一侧')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if '__main__' == __name__:
    sys.exit(main())

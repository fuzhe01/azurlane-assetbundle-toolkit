#!/usr/bin/env python3
"""任务1 定案：用**已验证可靠**的 CDP 像素判据，逐档观察 `ShoseOff` 的左右效果。

## 为什么放弃 moc3 离线路线
`art_mesh.keyform_binding_band_indices` 的索引空间与 `keyform_binding_band.*` 的
**不是同一个**（前者 max=67、后者长 343、binding 总数 422）⇒ 我连对三次都没对齐。
**⇒ 换已验证的仪器（CDP 截图 + 阴性对照 + 分带），不跟格式死磕。**

## 判据（真源对齐：只用 ShoseOff 一个参数）
对 `ShoseOff ∈ {-1, 0, 1}` 三档各截一张，逐对比较四等分带：
| 比较 | 期望 |
|---|---|
| 0 → 1（穿 → 脱）| 左右两侧都应有净变化 |
| 0 → -1 | 是否也有？-1 是真源**不写**的档 |
| 阴性对照 | 同态两次应 ≈0 |

**⚠️ 必须写 `_savedParameters`**，否则 `loadParameters` 每帧复原（§239，本轮踩过 3 次）。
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
PREF = os.path.join(ROOT, '.diag', 't2st')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10116)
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
        if ia.size != ib.size:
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
    print(f'任务1：ShoseOff 单参数的三档 × 左右（{a.model}）')
    print('=' * 92)

    # 冻结 idle，让三档之间只剩参数差异（但**不冻结呼吸/物理**——用户症状与它们相关）
    print(f'  冻结: {ev(chr(40) + chr(41) + "=>{const m=window.__l2ModelRef(); const im=m.internalModel;"
              "const mm=im.motionManager; const d=[];"
              "try{if(mm&&mm.groups){if(!mm.__b)mm.__b=mm.groups.idle; mm.groups.idle=\x27__fz__\x27; d.push(\x27idleOff\x27);}}catch(e){}"
              "try{mm.queueManager.stopAllMotions(); d.push(\x27mot\x27);}catch(e){}"
              "return d.join(\x27,\x27);}()", 30)}')

    def pin(v):
        """写值 + 写 _savedParameters（否则 loadParameters 复原）"""
        return ev("""(()=>{
          const m=window.__l2ModelRef(); const c=m.internalModel.coreModel;
          const ix=c.getParameterIndex('ShoseOff');
          try{ c.setParameterValueById('ShoseOff', %s); }catch(e){}
          try{
            if(c._savedParameters && ix>=0 && ix<c._savedParameters.length)
              c._savedParameters[ix]=%s;
          }catch(e){}
          try{ c.update(); }catch(e){}
          return +c.getParameterValueByIndex(ix);
        })()""" % (v, v), 25)

    def readall():
        return ev("""(()=>{
          const m=window.__l2ModelRef(); const c=m.internalModel.coreModel;
          const ix=c.getParameterIndex('ShoseOff');
          return JSON.stringify({ShoseOff:+c.getParameterValueByIndex(ix),
            Param352:+c.getParameterValueByIndex(c.getParameterIndex('Param352'))});
        })()""", 25)

    shots = {}
    for v in (-1, 0, 1):
        pin(v)
        time.sleep(1.2)
        print(f'\n【档 {v}】读回 {readall()}')
        shots[v] = shot()
        print(f'  截图 {"OK" if shots[v] else "失败"}')

    print('\n' + '=' * 92)
    print('【逐对比较】')
    print('=' * 92)
    pairs = [(-1, 0, '脱(-1)→穿(0)'), (0, 1, '穿(0)→脱(1)'), (-1, 1, '脱(-1)→脱(1)')]
    for lo, hi, name in pairs:
        t, b = stats(shots[lo], shots[hi])
        left, right = b[0] + b[1], b[2] + b[3]
        print(f'  {name:<16} 变化 {t:<7} 带 {b}  左 {left} / 右 {right}')

    # 阴性对照：同档两次
    pin(1); time.sleep(1.2); c1 = shot()
    pin(1); time.sleep(1.2); c2 = shot()
    t, b = stats(c1, c2)
    print(f'  {"阴性对照(1→1)":<16} 变化 {t:<7} 带 {b}')

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    print('''  · `穿(0)→脱(1)` 左右都>0 ⇒ **一个参数确实控两只鞋**（真源就是如此）
  · `脱(-1)→穿(0)` 若也有大量变化 ⇒ `-1` 是真源不写的档，我们切到它是错的
  · 阴性对照应 ≈ 0''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if '__main__' == __name__:
    sys.exit(main())

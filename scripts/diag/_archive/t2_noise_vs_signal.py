#!/usr/bin/env python3
"""判 A/B 里 B 组的残余变化（左 3599 / 右 3338）是本底噪声还是真实效果。

## 已知
```
A 组（有 COSTUME_LINK）:     左 39338 / 右 65623
B 组（清空 COSTUME_LINK）:   左  3599 / 右  3338
```
**⇒ 差 10~20 倍。必须分清 B 组那 7000 像素是「真有效果但很弱」还是「噪声」**

## 判据
跑 **三次点击**，比较「每次点击的净变化」是否**稳定**：
- 稳定 ⇒ 是真效果（有信号）
- 随机波动 ⇒ 是噪声

同时加**双阴性对照**（连续两段不点击），看噪声基线。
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
PREF = os.path.join(ROOT, '.diag', 't2ab2')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10114)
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
        # 2026-11-05：截图尺寸会变（页面重排/滚动条出现）⇒ 必须校验，否则
        # `pb[x, y]` 会 IndexError（实测噪声#2 就撞上了）。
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
    print(f'B 组残余变化是噪声还是信号（{a.model}）')
    print('=' * 92)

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
    if cx is None:
        print('✗ 无坐标')
        ws.close()
        return 1

    def click():
        return ev(f"""(()=>{{
          const wrap=document.getElementById('l2wrap');
          const mk=(tp)=>new PointerEvent(tp, {{bubbles:true,cancelable:true,
            clientX:{cx}, clientY:{cy}, pointerId:1, pointerType:'mouse',
            button:0, buttons:(tp==='pointerup'?0:1)}});
          wrap.dispatchEvent(mk('pointerdown'));
          try{{ window.dispatchEvent(new PointerEvent('pointerup', {{bubbles:true,
            clientX:{cx}, clientY:{cy}, pointerId:1, button:0}})); }}catch(e){{}}
          return 1;
        }})()""", 30)

    # 清空 COSTUME_LINK，进入 B 组状态
    ev("""(()=>{ const CL=window.COSTUME_LINK; if(CL){ for(const k in CL) delete CL[k]; } return 1; })()""", 25)
    print(f'  COSTUME_LINK 已清空: {ev("(()=>JSON.stringify(Object.keys(window.COSTUME_LINK||{})))()", 20)}')

    print(f'\n【三次噪声基线（不点击）】')
    bases = []
    for i in range(3):
        imA = shot()
        time.sleep(2.5)
        imB = shot()
        t, b = stats(imA, imB)
        bases.append(t)
        print(f'  噪声#{i+1}: {t}  带 {b}')

    print(f'\n【三次点击】')
    clicks = []
    for i in range(3):
        imA = shot()
        click()
        time.sleep(2.5)
        imB = shot()
        t, b = stats(imA, imB)
        clicks.append(t)
        print(f'  点击#{i+1}: {t}  带 {b}')

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    print(f'  噪声基线: {bases}')
    print(f'  点击效果: {clicks}')
    print()

    def cv(xs):
        xs = [x for x in xs if x > 0]
        if len(xs) < 2:
            return None
        mu = sum(xs) / len(xs)
        var = sum((x - mu) ** 2 for x in xs) / len(xs)
        return (var ** 0.5) / mu if mu else None

    cvn, cvc = cv(bases), cv(clicks)
    print(f'  变异系数(CV)  噪声 {cvn:.1%}  点击 {cvc:.1%}' if cvn and cvc else '  CV 算不出')
    print()
    print('''  ⚠️ 判据说明（上一版写反了）：
    噪声基线波动 1 个数量级（13286~145562）——因为 idle 动画本身在动，
    每 2.5 秒的帧差取决于当期动作/呼吸相位，**不是稳定基准**。
    ⇒ **不能用「点击中位数 vs 噪声中位数」比较**（噪声中位可能恰好撞上大动作帧）。
    ⇒ 正确判据是**信号自身的稳定性**：真效果每次点击都应同量级；
       随机噪声则每次都不同。''')
    print()
    if cvc is not None and cvn is not None:
        if cvc < cvn * 0.5:
            print(f'  ⇒ 点击 CV({cvc:.1%}) 远小于噪声 CV({cvn:.1%})')
            print('     ⇒ **点击是稳定信号，B 组确实有效果**（COSTUME_LINK 只是放大器，非开关）')
        else:
            print(f'  ⇒ 点击 CV({cvc:.1%}) 与噪声 CV({cvn:.1%}) 同量级')
            print('     ⇒ 无法区分，需换判据（建议冻结 idle 后重测）')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

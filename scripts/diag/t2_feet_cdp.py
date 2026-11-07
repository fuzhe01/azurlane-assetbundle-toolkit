#!/usr/bin/env python3
"""用 CDP `Page.captureScreenshot` 做像素判据（避开 WebGL preserveDrawingBuffer 问题）。

## 上一版为什么 tot=0
`drawImage(webglCanvas)` 在 `preserveDrawingBuffer=false` 时读到的是**空白缓冲区**，
两侧都空白 ⇒ 差 0。这是仪器失效，不是「没变化」。

## 本判据
用 CDP 原生截图（合成器输出，一定拿到真实画面），在 Python 侧逐像素比较并分带统计。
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
PREF = os.path.join(ROOT, '.diag', 't2feet2')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('t2_feet_cdp'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10110)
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

    def call(method, params=None, t=90):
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
        data = (r or {}).get('data')
        if not data:
            return None
        return Image.open(io.BytesIO(base64.b64decode(data))).convert('RGB')

    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(4)

    print('=' * 92)
    print(f'「切几只脚」CDP 截图判据（{a.model}）')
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
      return JSON.stringify({cx:wr.left+g.x, cy:wr.top+g.y, nVis:b.nVis});
    })()""", 30)
    print(f'  热区: {v}')
    try:
        j = json.loads(v) if isinstance(v, str) else {}
        cx, cy = j.get('cx'), j.get('cy')
    except Exception:
        cx = cy = None
    if cx is None:
        print('✗ 无坐标')
        ws.close()
        return 1

    print(f'\n【① 点击前截图】')
    im0 = shot()
    print(f'  {"拿到" if im0 else "失败"}  {im0.size if im0 else ""}')

    print(f'\n【①-b 阴性对照：不点击，等同样 2.5 秒，再截一张】')
    time.sleep(2.5)
    im_ctl = shot()
    print(f'  {"拿到" if im_ctl else "失败"}  {im_ctl.size if im_ctl else ""}')

    print(f'\n【② 真实点击】')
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
    time.sleep(2.5)

    print(f'\n【③ 点击后截图 + 比较】')
    im1 = shot()
    print(f'  {"拿到" if im1 else "失败"}  {im1.size if im1 else ""}')

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    if not (im0 and im1) or im0.size != im1.size:
        print('  ✗ 截图不可比')
        ws.close()
        return 2

    def stats(ia, ib, tag):
        pa, pb = ia.load(), ib.load()
        w, h = ia.size
        band = [0, 0, 0, 0]
        tot = 0
        minx, maxx, miny, maxy = w, -1, h, -1
        for y in range(0, h, 2):
            for x in range(0, w, 2):
                a0, a1 = pa[x, y], pb[x, y]
                if (abs(a0[0] - a1[0]) > 12 or abs(a0[1] - a1[1]) > 12
                        or abs(a0[2] - a1[2]) > 12):
                    k = min(3, int(x / (w / 4)))
                    band[k] += 1
                    tot += 1
                    minx = min(minx, x); maxx = max(maxx, x)
                    miny = min(miny, y); maxy = max(maxy, y)
        print(f'  [{tag}] 变化 {tot}  带 {band}  bbox {[minx, miny, maxx, maxy] if tot else None}')
        return tot, band

    print(f'  画布 {im0.size[0]}x{im0.size[1]}')
    t_ctl, b_ctl = stats(im0, im_ctl, '阴性对照(不点,2.5s)')
    t_clk, b_clk = stats(im_ctl, im1, '点击前→点击后')

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    print(f'  阴性对照 {t_ctl}  /  点击 {t_clk}')
    print()
    if t_ctl >= t_clk:
        print('  ⚠️ **阴性对照与点击变化同量级 ⇒ 这个判据无区分力**')
        print('     （idle 动画本身就在动，2.5 秒内的帧差被误当成点击效果）')
        print('     ⇒ 必须冻结呼吸/物理，或用更短的间隔+更严的阈值')
    else:
        print(f'  ✅ 点击变化显著大于阴性对照（{t_clk} vs {t_ctl}）')
        net = [max(0, b_clk[i] - b_ctl[i]) for i in range(4)]
        print(f'  扣除本底后的净变化（四等分带）: {net}')
        left = net[0] + net[1]
        right = net[2] + net[3]
        print(f'  净变化 左半 {left} / 右半 {right}')
        if left > 0 and right > 0:
            print('  ⇒ **两侧都有净变化** ⇒ 这个开关确实跨左右（双脚）')
        elif left > 0 or right > 0:
            print('  ⇒ 只有一侧有净变化 ⇒ 单脚开关')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

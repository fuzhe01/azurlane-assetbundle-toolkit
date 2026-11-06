#!/usr/bin/env python3
"""A/B：关掉 `COSTUME_LINK` 后，点一次 `ShoseOff` 是否**仍然双脚都变**。

## 目的
§256 已证明：现状下点一次，左右两侧净变化 47315 / 65754（双脚都变）。
但`COSTUME_LINK` 是我自造的（真源无此机制）。若关掉它**仍然双脚都变**
⇒ 它多余 ⇒ 应删除。

## 做法
通过 `window.__l2CostumeLinkOff` 开关（临时置空 COSTUME_LINK 的运行时副本）。
A 组：link 生效（现状）
B 组：link 关闭
两组都做「点击前 → 点击后」+ 阴性对照。

## 判据
| 组 | 期望 |
|---|---|
| A | 左右都变（已知）|
| B | 若左右都变 ⇒ COSTUME_LINK 多余 |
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
PREF = os.path.join(ROOT, '.diag', 't2ab')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10112)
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
    print(f'A/B：COSTUME_LINK 是否多余（{a.model}）')
    print('=' * 92)

    # 暴露一个临时开关：改写 COSTUME_LINK 的运行时副本
    has_exit = ev("(()=>{ return typeof window.COSTUME_LINK; })()", 20)
    print(f'  window.COSTUME_LINK 类型: {has_exit}')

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

    def onoff(tag):
        im_pre = shot(); time.sleep(2.5); im_ctl = shot()
        click(); time.sleep(2.5); im_post = shot()
        tc, bc = stats(im_pre, im_ctl)
        tk, bk = stats(im_ctl, im_post)
        net = [max(0, bk[i] - bc[i]) for i in range(4)]
        print(f'\n  [{tag}]')
        print(f'    阴性对照 {tc}  带 {bc}')
        print(f'    点击     {tk}  带 {bk}')
        print(f'    净变化带 {net}  左 {net[0]+net[1]} / 右 {net[2]+net[3]}')
        return net

    # A 组：现状（COSTUME_LINK 生效）
    netA = onoff('A 组（COSTUME_LINK 生效）')

    # B 组：关掉 COSTUME_LINK
    print('\n  ── 关闭 COSTUME_LINK ──')
    r = ev("""(()=>{
      // COSTUME_LINK 是 const，不能直接改；但可以清空它引用的对象（运行时生效）
      try{
        const CL = window.COSTUME_LINK;
        if(!CL) return 'no-window-export';
        for(const k in CL) delete CL[k];
        return 'cleared:'+Object.keys(CL).length;
      }catch(e){ return 'ERR:'+e; }
    })()""", 30)
    print(f'  关闭结果: {r}')

    netB = onoff('B 组（COSTUME_LINK 已清空）')

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    la, ra = netA[0] + netA[1], netA[2] + netA[3]
    lb, rb = netB[0] + netB[1], netB[2] + netB[3]
    print(f'  A 组净变化 左 {la} / 右 {ra}')
    print(f'  B 组净变化 左 {lb} / 右 {rb}')
    print()
    if lb > 0 and rb > 0:
        print('  ⇒ **关掉 COSTUME_LINK 后左右两侧仍然都变** ⇒ 它多余，应删除')
    elif lb > 0 or rb > 0:
        print('  ⇒ 关掉后只有一侧变 ⇒ **COSTUME_LINK 是双脚的必要条件**，必须保留')
    else:
        print('  ⇒ 关掉后完全不变 ⇒ 需查是不是按钮状态已切换了两次')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

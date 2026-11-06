#!/usr/bin/env python3
"""只读终验：idle9 下点击 TouchDrag17 → **画面**是否真的变化（CDP 截图 + 阴性对照）。

## 为什么必须比像素
```
外部读 getParameterValueByIndex → 被 loadParameters 复原（第 4 次踩）
commit 内采样 → 已证明写入生效（ShoseOff=1）
⇒ 最终判据必须是**画面**
```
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
PREF = os.path.join(ROOT, '.diag', 'fixpix')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--pose', default='idle9')
    ap.add_argument('--port', type=int, default=10164)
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
    print(f'终验：{a.pose} 下点 TouchDrag17，画面是否变化（{a.model}）')
    print('=' * 94)

    ev("(()=>{ try{ window.__l2play(%s); }catch(e){} return 1; })()" % json.dumps(a.pose), 30)
    time.sleep(3.0)
    # 冻结 motion（保留呼吸/物理），让帧差只反映参数
    ev("""(function(){
      const m=window.__l2ModelRef(), im=m.internalModel, mm=im.motionManager, d=[];
      try{ if(mm&&mm.groups){ if(!mm.__b) mm.__b=mm.groups.idle; mm.groups.idle='__hz_frozen__'; d.push(1);} }catch(e){}
      try{ mm.queueManager.stopAllMotions(); d.push(2); }catch(e){}
      return d.join(',');
    })()""", 30)
    time.sleep(1.5)

    v = ev("""(()=>{
      const m=window.__l2ModelRef(); const im=m.internalModel;
      const wrap=document.getElementById('l2wrap');
      const ppu=im.pixelsPerUnit||1;
      const cux=im.width/ppu, cuy=im.height/ppu;
      const s=m.scale? m.scale.x:1; const mx=m.x||0, my=m.y||0;
      const r=wrap.getBoundingClientRect();
      const bs=(window.__l2CostumeBoxes?window.__l2CostumeBoxes():[])||[];
      const b=bs.find(o=>o.id==='ShoseOff');
      if(!b) return null;
      const Vx=(b.box.x0+b.box.x1)/2, Vy=(b.box.y0+b.box.y1)/2;
      const cx=r.left+mx+(Vx+cux/2)*ppu*s;
      const cy=r.top +my+(cuy/2-Vy)*ppu*s;
      return JSON.stringify({cx:+cx.toFixed(0), cy:+cy.toFixed(0)});
    })()""", 30)
    print(f'  定位: {v}')
    try:
        j = json.loads(v) if isinstance(v, str) else {}
        cx, cy = j.get('cx'), j.get('cy')
    except Exception:
        cx = cy = None
    if cx is None:
        print('✗ 无坐标')
        ws.close()
        return 1

    print(f'\n【① 阴性对照（不点，2.5s）】')
    imA = shot(); time.sleep(2.5); imB = shot()
    tn, bn = stats(imA, imB)
    print(f'  噪声 {tn}  带 {bn}')

    print(f'\n【② 真实点击 ({cx},{cy})】')
    ev("""(()=>{
      const wrap=document.getElementById('l2wrap');
      const mk=(tp)=>new PointerEvent(tp, {bubbles:true,cancelable:true,
        clientX:%d, clientY:%d, pointerId:1, pointerType:'mouse',
        button:0, buttons:(tp==='pointerup'?0:1)});
      wrap.dispatchEvent(mk('pointerdown'));
      try{ window.dispatchEvent(new PointerEvent('pointerup', {bubbles:true,
        clientX:%d, clientY:%d, pointerId:1, button:0})); }catch(e){}
      return 1;
    })()""" % (cx, cy, cx, cy), 30)
    time.sleep(2.0)
    imC = shot()

    print(f'\n【③ 再点一次】')
    ev("""(()=>{
      const wrap=document.getElementById('l2wrap');
      const mk=(tp)=>new PointerEvent(tp, {bubbles:true,cancelable:true,
        clientX:%d, clientY:%d, pointerId:1, pointerType:'mouse',
        button:0, buttons:(tp==='pointerup'?0:1)});
      wrap.dispatchEvent(mk('pointerdown'));
      try{ window.dispatchEvent(new PointerEvent('pointerup', {bubbles:true,
        clientX:%d, clientY:%d, pointerId:1, button:0})); }catch(e){}
      return 1;
    })()""" % (cx, cy, cx, cy), 30)
    time.sleep(2.0)
    imD = shot()

    print('\n' + '=' * 94)
    print('【判读】')
    print('=' * 94)
    t1, b1 = stats(imB, imC)
    t2, b2 = stats(imC, imD)
    net1 = [max(0, b1[i] - bn[i]) for i in range(4)]
    print(f'  阴性对照 {tn}  带 {bn}')
    print(f'  点一次   {t1}  带 {b1}   净 {net1}（左 {net1[0]+net1[1]} / 右 {net1[2]+net1[3]}）')
    print(f'  点两次   {t2}  带 {b2}')
    print()
    if sum(net1) > 500:
        print('  ⇒ **点击确实改变画面** ⇒ TouchDrag17 已可点')
    else:
        print('  ⇒ 画面未变（或变化被噪声掩盖）')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

#!/usr/bin/env python3
"""最终判据：「游戏里到底切几只脚」—— 用**产品自己的点击路径**观察真实运行时。

## 为什么前面几轮都不可靠
| 尝试 | 问题 |
|---|---|
| 外部读 op | `loadParameters` 复原，读到的是复原值 |
| 手动 setParameterValueById | 同理，且不写 `_savedParameters` 就完全无效 |
| moc3 离线 | `keyform_position.xys` 是**局部坐标**，分左右无意义 |
| 冻结姿态 | 冻结会改变可见件集合，与真实运行不同 |

## 本判据（唯一可靠的）
1. **不冻结、不手动写**
2. 用**真实 DOM 点击**（走产品 `onUp` → `costumeToggle`）
3. 在**点击前后各截一张 canvas 图**，逐像素比较
4. 按 x 分带统计「变化像素落在哪」

⇒ 这就是用户眼睛看到的东西，不含任何仪器假设。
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
PREF = os.path.join(ROOT, '.diag', 't2feet')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10108)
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
                    det = (r['exceptionDetails'].get('exception')) or {}
                    return '__EXC:' + str(det.get('description') or '')[:150]
                return r.get('result', {}).get('value')
        return None

    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(4)

    print('=' * 92)
    print(f'「切几只脚」像素判据（{a.model}，不冻结、真实点击）')
    print('=' * 92)

    # 拿画布内像素统计函数
    SETUP = """(()=>{
      const cv=document.querySelector('#l2wrap canvas')||document.querySelector('canvas');
      if(!cv) return JSON.stringify({no:'canvas'});
      const g=cv.getContext('2d', {willReadFrequently:true}) || cv.getContext('webgl2');
      window.__pxShot=()=>{
        const w=cv.width, h=cv.height;
        // 用 2D 副本读像素（WebGL 直接 readPixels 会丢）
        const tmp=document.createElement('canvas'); tmp.width=w; tmp.height=h;
        const t2=tmp.getContext('2d');
        t2.drawImage(cv,0,0);
        return {w, h, data:t2.getImageData(0,0,w,h).data};
      };
      return JSON.stringify({w:cv.width, h:cv.height});
    })()"""

    r = ev(SETUP, 40)
    print(f'\n  画布: {r}')

    # 点击目标：ShoseOff 热区中心
    v = ev("""(()=>{
      const bs=(window.__l2CostumeBoxes?window.__l2CostumeBoxes():[])||[];
      const b=bs.find(o=>o.id==='ShoseOff');
      if(!b) return JSON.stringify({no:'热区缺失'});
      const m=window.__l2ModelRef(); const im=m.internalModel;
      const ppu=im.pixelsPerUnit||1;
      const cux2=im.width/ppu, cuy2=im.height/ppu;
      const g=m.toGlobal(new PIXI.Point(((b.box.x0+b.box.x1)/2+cux2/2)*ppu,
                                        (cuy2/2-(b.box.y0+b.box.y1)/2)*ppu));
      const wr=document.getElementById('l2wrap').getBoundingClientRect();
      return JSON.stringify({cx:wr.left+g.x, cy:wr.top+g.y,
                             nVis:b.nVis, prio:b.prio, hasGeo:b.hasGeo});
    })()""", 30)
    print(f'  热区: {v}')
    try:
        j = json.loads(v) if isinstance(v, str) else {}
        cx, cy = j.get('cx'), j.get('cy')
    except Exception:
        cx = cy = None
    if cx is None:
        print('✗ 拿不到坐标')
        ws.close()
        return 1

    # 像素统计：按 x 分 4 带
    STAT = """(a, b) => {
      const da=a.data, db=b.data, w=a.w, h=a.h;
      const band=[0,0,0,0]; let tot=0;
      for(let y=0;y<h;y++){
        for(let x=0;x<w;x++){
          const i=(y*w+x)*4;
          if(Math.abs(da[i]-db[i])>12 || Math.abs(da[i+1]-db[i+1])>12 || Math.abs(da[i+2]-db[i+2])>12){
            const k=Math.min(3, Math.floor(x/(w/4)));
            band[k]++; tot++;
          }
        }
      }
      return JSON.stringify({tot, w, h, band});
    }"""

    print(f'\n【① 点击前快照】')
    s0 = ev("(()=>{ window.__A=window.__pxShot(); return JSON.stringify({w:__A.w,h:__A.h}); })()", 90)
    print(f'  {s0}')

    print(f'\n【② 真实点击 ({cx:.0f},{cy:.0f})】')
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
    time.sleep(2.0)

    print(f'\n【③ 点击后快照 + 逐像素比较】')
    r = ev("""(()=>{
      window.__B=window.__pxShot();
      const a=window.__A, b=window.__B;
      const da=a.data, db=b.data, w=a.w, h=a.h;
      const band=[0,0,0,0]; let tot=0;
      let minx=1e9,maxx=-1,miny=1e9,maxy=-1;
      for(let y=0;y<h;y++) for(let x=0;x<w;x++){
        const i=(y*w+x)*4;
        if(Math.abs(da[i]-db[i])>12||Math.abs(da[i+1]-db[i+1])>12||Math.abs(da[i+2]-db[i+2])>12){
          const k=Math.min(3,Math.floor(x/(w/4)));
          band[k]++; tot++;
          if(x<minx)minx=x; if(x>maxx)maxx=x;
          if(y<miny)miny=y; if(y>maxy)maxy=y;
        }
      }
      return JSON.stringify({tot, w, h, band,
        bbox: tot? [minx,miny,maxx,maxy] : null});
    })()""", 120)
    print(f'  {r}')

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    try:
        k = json.loads(r) if isinstance(r, str) else {}
    except Exception:
        k = {}
    w = k.get('w') or 1
    print(f'  变化像素 {k.get("tot")} / {w}x{k.get("h")}')
    band = k.get('band') or [0, 0, 0, 0]
    print(f'  四等分带（左→右）: {band}')
    print(f'  变化包围盒: {k.get("bbox")}')
    print()
    if k.get('tot', 0) > 0:
        left = band[0] + band[1]
        right = band[2] + band[3]
        print(f'  左半 {left} / 右半 {right}')
        if left > 0 and right > 0:
            print('  ⇒ **两侧都有变化** ⇒ 这个开关确实跨左右')
        else:
            print('  ⇒ 只有一侧变化')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

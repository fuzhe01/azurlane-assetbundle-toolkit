#!/usr/bin/env python3
"""任务1 关键修正：在**鞋可见的姿态**下测（login 姿态鞋只有 1 件可见，分不出左右）。

## 已知
```
login 姿态: ShoseOff 热区 nVis=1   ← 鞋几乎不可见
切档成功: 0→1→0，Param352 联动 1→0  ✅ 参数层面完全对
但像素差分被 idle 噪声淹没（噪声 151033，信号分不出）
```

## 做法
1. 先播 `idle9`（既有记录：该姿态下鞋可见 15 件）
2. **冻结** motion（防止继续切动作）
3. 用产品入口 `__costumeToggle` 切档
4. CDP 截图 + 阴性对照 + 分带

## 为什么冻结 motion 但不冻结呼吸
用户症状「和呼吸层相关」⇒ 保留呼吸/物理，只停 motion 与 idle 轮转，
这样帧差只剩「呼吸 + 参数」两部分，而呼吸是连续的、阴性对照能扣掉。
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
PREF = os.path.join(ROOT, '.diag', 't2vis')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--pose', default='idle9')
    ap.add_argument('--port', type=int, default=10122)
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
        if not (ia and ib):
            return -1, [0, 0, 0, 0], None
        if ia.size != ib.size:
            # 尺寸变化 = 页面重排，裁到共同区域
            w = min(ia.size[0], ib.size[0])
            h = min(ia.size[1], ib.size[1])
            ia = ia.crop((0, 0, w, h))
            ib = ib.crop((0, 0, w, h))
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
        return tot, band, (w, h)

    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(4)

    print('=' * 92)
    print(f'任务1：在鞋可见姿态下测（{a.model} / pose={a.pose}）')
    print('=' * 92)

    # 1. 播目标姿态
    print(f'\n【① 播放 {a.pose}】')
    print(f'  {ev("(()=>{ try{ return JSON.stringify({ok:window.__l2play(%s)}); }catch(e){ return JSON.stringify({err:''+e}); } })()" % json.dumps(a.pose), 30)}')
    time.sleep(3.0)

    # 2. 冻结 motion（保留呼吸/物理）
    print(f'\n【② 冻结 motion（保留呼吸/物理）】')
    print(f'  {ev("""(function(){
      const m=window.__l2ModelRef(), im=m.internalModel, mm=im.motionManager, d=[];
      try{ if(mm&&mm.groups){ if(!mm.__b) mm.__b=mm.groups.idle; mm.groups.idle=__hz_frozen__; d.push(1); } }catch(e){}
      try{ mm.queueManager.stopAllMotions(); d.push(2); }catch(e){}
      return d.join(',');
    })()""", 30)}')

    # 3. 看鞋可见件数
    def nvis():
        return ev("""(()=>{
          const bs=(window.__l2CostumeBoxes?window.__l2CostumeBoxes():[])||[];
          const b=bs.find(o=>o.id==='ShoseOff');
          return JSON.stringify({nVis:b?b.nVis:null, n:b?b.n:null});
        })()""", 25)

    print(f'\n【③ 鞋热区可见件】 {nvis()}')
    time.sleep(1.0)
    print(f'  {nvis()}')

    cur = lambda: ev("""(()=>{
      const c=window.__l2ModelRef().internalModel.coreModel;
      return JSON.stringify({S:+c.getParameterValueByIndex(c.getParameterIndex('ShoseOff'))});
    })()""", 25)
    print(f'\n【④ 初始值】 {cur()}')

    # 5. 阴性对照
    print(f'\n【⑤ 阴性对照（不切，2.5s）】')
    imA = shot()
    time.sleep(2.5)
    imB = shot()
    tn, bn, szn = stats(imA, imB)
    print(f'  噪声 {tn}  带 {bn}  尺寸 {szn}')

    # 6. 切档
    print(f'\n【⑥ 切档】')
    ev("(()=>{ try{ window.__costumeToggle('ShoseOff'); }catch(e){} return 1; })()", 25)
    time.sleep(2.5)
    print(f'  读回 {cur()}')
    imC = shot()

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    tc, bc, szc = stats(imB, imC)
    print(f'  切档变化 {tc}  带 {bc}  尺寸 {szc}')
    net = [max(0, bc[i] - bn[i]) for i in range(4)]
    left, right = net[0] + net[1], net[2] + net[3]
    print(f'  净变化带 {net}  左 {left} / 右 {right}')
    print()
    if left > 0 and right > 0:
        print('  ⇒ **一个参数同时改变左右两侧** ⇒ 真源就是「一参数控两鞋」')
        print('  ⇒ 删除 COSTUME_LINK 正确（用户要求），双脚由 ShoseOff 自己完成')
    elif left > 0 or right > 0:
        print('  ⇒ 只变一侧 ⇒ 需看是哪一侧、以及鞋在该姿态的位置')
    else:
        print('  ⇒ 无净变化 ⇒ 该姿态下鞋仍不可见或参数未生效')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if '__main__' == __name__:
    sys.exit(main())

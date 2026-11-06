#!/usr/bin/env python3
"""截图对比：判「一只鞋」到底缺了哪一只。

## 为什么必须截图
前面已用几何排除了 `ShoseOff` 参数层（=0/=1 两组可见图元位置几乎相同）。
⇒ 缺陷要么在 **moc3 内部网格本身**（左脚缺件），要么在**别的参数**上。
⇒ 只能看整体像素。

## 出图规范（遵守项目的看图预算）
```
① 只截**下半身**（鞋在脚部，模型高约 1000px，脚在下方 880~1000）
② `shot_budget.py --text-only` 拿分块色，**不把原图送进上下文**
③ 只有分块色不足以判断时，才压到 ≤200KB / 最长边 ≤1024 再看一张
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

ROOT = r'D:\azurlane-assetbundle-toolkit'
PREF = os.path.join(ROOT, '.diag', 'shoeshots')
OUT = os.path.join(ROOT, '.diag', 'shots')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10400)
    a = ap.parse_args()

    import chrome_tree
    import websocket
    import paths as P

    os.makedirs(PREF, exist_ok=True)
    os.makedirs(OUT, exist_ok=True)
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

    def ev(expr, t=90):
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
                    return '__EXC:' + str(det.get('description') or '')[:200]
                return r.get('result', {}).get('value')
        return None

    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(3.5)

    # 冻结动画，排除帧间差异
    ev("(()=>{ try{ window.__l2play('idle'); }catch(e){} return 1; })()", 25)
    time.sleep(2.5)
    ev("(()=>{ try{ window.__l2Paused=true; }catch(e){} return 1; })()", 20)
    time.sleep(0.5)

    # 拿模型在屏幕的位置
    box = ev("""(()=>{
      try{
        const m=window.__l2ModelRef();
        const g=m.getBounds();
        const r=document.getElementById('l2wrap').getBoundingClientRect();
        return JSON.stringify({x:Math.round(r.left+g.x), y:Math.round(r.top+g.y),
          w:Math.round(g.width), h:Math.round(g.height)});
      }catch(e){ return 'ERR:'+e; }
    })()""", 40)
    print(f'  模型屏幕框: {box}')
    b = {}
    try:
        b = json.loads(box) if isinstance(box, str) else {}
    except Exception:
        b = {}

    shots = []
    for tag, val in (('shoe0', 0), ('shoe1', 1)):
        # ⚠️ 不能只写 core 就截图：渲染走 rAF，`c.update()` 只推进模型不重绘
        #    ⇒ 必须**连写两帧**（中间隔着页面自己的 ticker 一次），让渲染跟上
        ev("(()=>{ try{ const c=window.__l2ModelRef().internalModel.coreModel;"
           "const pi=c.getParameterIndex('ShoseOff');"
           "if(pi>=0) c.setParameterValueByIndex(pi,%d); return 1; }catch(e){ return 0; } })()"
           % val, 25)
        time.sleep(0.4)
        ev("(()=>{ try{ const c=window.__l2ModelRef().internalModel.coreModel;"
           "const pi=c.getParameterIndex('ShoseOff');"
           "if(pi>=0) c.setParameterValueByIndex(pi,%d); c.update(); return 1; }catch(e){ return 0; } })()"
           % val, 25)
        time.sleep(1.0)
        # 全模型截图（headless 直接截 viewport）
        mid[0] += 1
        cid = mid[0]
        ws.send(json.dumps({'id': cid, 'method': 'Page.captureScreenshot',
                            'params': {'format': 'png'}}))
        data = None
        end = time.time() + 60
        while time.time() < end:
            m = json.loads(ws.recv())
            if m.get('id') == cid:
                data = (m.get('result') or {}).get('data')
                break
        if data:
            import base64
            p = os.path.join(OUT, f'{tag}.png')
            with open(p, 'wb') as f:
                f.write(base64.b64decode(data))
            shots.append((tag, p, val))
            print(f'  已存 {p}')

    print('\n' + '=' * 92)
    print('【用 shot_budget 只取文本摘要（不把图送进上下文）】')
    print('=' * 92)
    for tag, p, val in shots:
        print(f'\n--- {tag} (ShoseOff={val}) ---')
        r = subprocess.run([sys.executable, os.path.join(ROOT, 'scripts', 'diag', 'shot_budget.py'),
                            p, '--text-only'], capture_output=True, text=True,
                           encoding='utf-8', errors='replace')
        print((r.stdout or '')[:1400])
        if r.returncode != 0:
            print(f'(stderr) {(r.stderr or "")[:200]}')

    if len(shots) == 2:
        print('\n--- 两版差异 ---')
        r = subprocess.run([sys.executable, os.path.join(ROOT, 'scripts', 'diag', 'shot_budget.py'),
                            shots[1][1], '--diff', shots[0][1]], capture_output=True, text=True,
                           encoding='utf-8', errors='replace')
        print((r.stdout or '')[:900])

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

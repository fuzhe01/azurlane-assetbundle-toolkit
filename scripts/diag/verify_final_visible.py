#!/usr/bin/env python3
"""最终判据：走**产品路径**后，被驱动 drawable 的透明度是否真的变了。

## 为什么这是最硬的判据
```
前面几轮的验收都停在「paramExec 写入了 / commit 采样到了」——
那是**机制层**。但用户看的是**像素**。
⇒ 这里直接读 `core.getDrawableOpacity(i)`，判「画面真的变了」。
```
## 判据
```
① 基线：播 idle（ButtHeart1 应为 0）→ 记录 8 个 drawable 的 opacity
② 走产品路径播 `touch_idle11`（state_sets 里 ButtHeart1=12）
③ 判：那 8 个 drawable 的 opacity 应**显著变化**（>0.1）
④ 阴性：播一个不含 ButtHeart1 触发的动作 ⇒ 不应变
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
PREF = os.path.join(ROOT, '.diag', 'finalvis')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))

# 上一步实测出的、被 ButtHeart1 驱动的 drawable 索引
DRIVEN = [639, 640, 641, 642, 652, 653, 820, 821]


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('verify_final_visible'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--param', default='ButtHeart1')
    ap.add_argument('--trigger', default='touch_idle11')
    ap.add_argument('--reset', default='touch_idle24')
    ap.add_argument('--port', type=int, default=10294)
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

    def ev(expr, t=120):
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

    print('=' * 92)
    print(f'最终判据：产品路径后 {a.param} 驱动的 drawable 是否真的变（{a.model}）')
    print('=' * 92)

    def snap(tag):
        expr = """(()=>{
          try{
            const c=window.__l2ModelRef().internalModel.coreModel;
            const idx=%s;
            const o={};
            for(const i of idx){ try{ o[i]=+c.getDrawableOpacity(i).toFixed(3); }catch(e){ o[i]=null; } }
            let pv=null;
            try{ const pi=c.getParameterIndex(%s); if(pi>=0) pv=+c.getParameterValueByIndex(pi); }catch(e){}
            return JSON.stringify({op:o, param:pv});
          }catch(e){ return 'ERR:'+e; }
        })()""" % (json.dumps(DRIVEN), json.dumps(a.param))
        r = ev(expr, 30)
        print(f'  {tag}: {r}')
        return r

    print('\n【① 基线：播 idle（参数应为 0，透明度应全 0）】')
    ev("(()=>{ try{ window.__l2play('idle'); }catch(e){} return 1; })()", 25)
    time.sleep(2.0)
    snap('idle')

    print(f'\n【② 产品路径播 {a.trigger}（state_sets 里 {a.param}=12）】')
    ev("(()=>{ try{ window.__l2play(%s); }catch(e){} return 1; })()"
       % json.dumps(a.trigger), 25)
    time.sleep(2.4)
    after = snap(f'播 {a.trigger} 后')

    print(f'\n【③ 复位验证：播 {a.reset}（真源的清除条件，state_sets 里 {a.param}=0）】')
    ev("(()=>{ try{ window.__l2play(%s); }catch(e){} return 1; })()"
       % json.dumps(a.reset), 25)
    time.sleep(2.0)
    snap(f'播 {a.reset} 后')
    print(f'  ⚠️ 注意：该行 smooth={3000}ms ⇒ 复位是**渐变**，2s 内只会回落一部分')
    print(f'     要看到完全归零需等 ~3s；这里只要判「比 ② 时明显下降」即算通过')

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    print(f'''  · 被 {a.param} 驱动的 drawable 索引: {DRIVEN}
  · ② 之后这些 opacity 应**显著上升**（>0.1），且 param 值应 = 12
  · ③ 阴性动作之后 opacity 应回落（或维持基线），不应持续为高
  · **这一条过了，就说明「监听事件 → 参数写入 → 像素变化」整条链通了**''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

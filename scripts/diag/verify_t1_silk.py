#!/usr/bin/env python3
"""验证 T1（丝袜固定）是否被 §311 落点修复**顺带修好**。

## 待证命题
```
T1 真因（§308 已定）：`touch_drag3.motion3.json` 里 Stock1/Stock2/ShoseOff
                     的曲线是 `[0,0,0,1.667,0]` = 整段恒 0
                     ⇒ 玩家设 1 也被拉回 0 ⇒ 「无论丝袜状态如何都播固定动画」

§311 落点修复后：我们的值**进快照** ⇒ 帧末 loadParameters 恢复它
⇒ **曲线应该拉不回**
⇒ 若成立，T1 已顺带修好（与「一只鞋」同源）
```

## 判据（必须有区分力）
```
① 设 Stock1=1 → 播 touch_drag3 → 全程（含播完）Stock1 必须保持 ≈1
② 设 Stock2=1 → 播 touch_drag3 → 同理
③ **阴性对照**：把落点改回 beforeModelUpdate 的行为**不能**模拟，
   改用「不设值直接播 touch_drag3」⇒ Stock1 应停在 0（曲线钉的）
   ⇒ 证明「保住 1」不是因为曲线本来就写 1
④ 阴性 2：播一个**含 Stock1 恒 0 曲线**的动作，但设值为 1 ⇒ 必须仍是 1
   （若变成 0 ⇒ 曲线赢 ⇒ 修复无效）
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

from assertkit import Assert

ROOT = r'D:\azurlane-assetbundle-toolkit'
PREF = os.path.join(ROOT, '.diag', 't1silk')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('verify_t1_silk'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10530)
    a = ap.parse_args()

    import chrome_tree
    import websocket
    import paths as P

    os.makedirs(PREF, exist_ok=True)
    pe = PREF.replace('\\', '\\\\')
    kill = "$ErrorActionPreference='SilentlyContinue';" \
           "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | " \
           f"Where-Object {{ $_.CommandLine -like '*{pe}*' }} | " \
           "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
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
                ws = websocket.create_connection(tt[0], timeout=240, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        print('✗ 连不上')
        return 2
    mid = [0]

    def ev(expr, t=150):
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

    a_ = Assert(f'T1 silk {a.model}')
    print('=' * 96)
    print('验证 T1（丝袜固定）是否被 §311 顺带修好')
    print('=' * 96)

    JS_READ = """(()=>{
      try{
        const c=window.__l2CoreRef();
        const out={};
        for(const n of ['Stock1','Stock2','ShoseOff']){
          const i=c.getParameterIndex(n);
          out[n]= (i>=0)? +c.getParameterValueByIndex(i).toFixed(3) : null;
        }
        const mm=window.__l2ModelRef().internalModel.motionManager;
        return JSON.stringify({v:out, cur:String((mm.state||{}).currentGroup||'')});
      }catch(e){ return 'ERR:'+e; }
    })()"""

    def read(tag):
        r = ev(JS_READ, 30)
        print(f'  {tag:<30} {str(r)[:220]}')
        try:
            return json.loads(r) if isinstance(r, str) else {}
        except Exception:
            return {}

    # ③ 先做阴性：不设值，播 touch_drag3
    print('\n【③ 阴性先行：不设值，播 touch_drag3（曲线应把它钉在 0）】')
    ev("(()=>{ try{ window.__l2play('idle'); }catch(e){} return 1; })()", 25)
    time.sleep(2.0)
    base = read('idle 基线')
    ev("(()=>{ try{ window.__l2play('touch_drag3'); }catch(e){} return 1; })()", 25)
    time.sleep(2.2)
    mid_t3 = read('touch_drag3 播放中')
    time.sleep(2.5)
    after_t3 = read('播完 +2.5s')

    b = base.get('v') or {}
    m = mid_t3.get('v') or {}
    af = after_t3.get('v') or {}
    a_.check('阴性：不设值时 Stock1 应停在 0（证明曲线真的在钉它）',
             {'idle': b.get('Stock1'), 'play': m.get('Stock1'), 'after': af.get('Stock1')},
             ok=(abs((m.get('Stock1') or 0)) < 0.3))

    # ① 设 Stock1=1，再播 touch_drag3
    print('\n【① 设 Stock1=1 → 播 touch_drag3 → 全程应保持 ≈1】')
    ev("(()=>{ try{ window.__l2play('idle'); }catch(e){} return 1; })()", 25)
    time.sleep(1.5)
    ev("(()=>{ try{ window.__l2CostumeById('Stock1', 1); }catch(e){} return 1; })()", 25)
    time.sleep(1.2)
    set1 = read('设 Stock1=1 后')
    ev("(()=>{ try{ window.__l2play('touch_drag3'); }catch(e){} return 1; })()", 25)
    time.sleep(2.2)
    play1 = read('touch_drag3 播放中')
    time.sleep(3.0)
    end1 = read('播完 +3s')

    s1 = set1.get('v') or {}
    p1 = play1.get('v') or {}
    e1 = end1.get('v') or {}
    print(f'\n  Stock1: 设置后={s1.get("Stock1")} 播放中={p1.get("Stock1")} 播完={e1.get("Stock1")}')
    a_.check('播放中 Stock1 必须保持 ≈1（不被恒 0 曲线拉回）',
             {'set': s1.get('Stock1'), 'play': p1.get('Stock1')},
             ok=(abs((p1.get('Stock1') or 0) - 1) < 0.3))
    a_.check('播完 Stock1 仍必须 ≈1（快照保住）',
             {'after': e1.get('Stock1')},
             ok=(abs((e1.get('Stock1') or 0) - 1) < 0.3))

    # ② Stock2 同测
    print('\n【② 设 Stock2=1 → 播 touch_drag3 → 同理】')
    ev("(()=>{ try{ window.__l2play('idle'); }catch(e){} return 1; })()", 25)
    time.sleep(1.5)
    ev("(()=>{ try{ window.__l2CostumeById('Stock2', 1); }catch(e){} return 1; })()", 25)
    time.sleep(1.2)
    s2 = read('设 Stock2=1 后')
    ev("(()=>{ try{ window.__l2play('touch_drag3'); }catch(e){} return 1; })()", 25)
    time.sleep(3.0)
    e2 = read('播放中/播后')
    print(f'\n  Stock2: 设置后={(s2.get("v") or {}).get("Stock2")} '
          f'播放后={(e2.get("v") or {}).get("Stock2")}')
    a_.check('播放 touch_drag3 期间 Stock2 必须保持 ≈1',
             {'set': (s2.get('v') or {}).get('Stock2'), 'after': (e2.get('v') or {}).get('Stock2')},
             ok=(abs(((e2.get('v') or {}).get('Stock2') or 0) - 1) < 0.3))

    a_.finish()
    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())
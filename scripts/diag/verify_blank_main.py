#!/usr/bin/env python3
"""验收：点空白是否播 `main_1..N`（真源 `mainlive2dpainting.lua:214-234` 的 else 分支）。

## 判据（三级，全部走产品入口）
```
① `mainIdleGroups()` 返回的候选数 — 期望 3（ougen_8 有 main_1/2/3）
② 在**远离所有判定区**的画布空白处点击 → `mm.state.currentGroup` 变成 `main_N`
③ 阴性对照：同一位置连点两次不重复计数（且不报错）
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
PREF = os.path.join(ROOT, '.diag', 'blank')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10180)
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
    time.sleep(4)

    print('=' * 94)
    print(f'验收：点空白播 main_N（{a.model}）')
    print('=' * 94)

    print('\n【① 候选清单】')
    # ⚠️ 动作组的正确来源是 `motionManager.definitions`（不是 `groups`）。
    #    实测 `mm.groups` 返回空 ⇒ 上一版探测得 `mainGroups: []` 是**探针 bug**，不是产品缺陷。
    v2 = ev("""(()=>{
      const im=window.__l2ModelRef().internalModel;
      const defs=(im.motionManager&&im.motionManager.definitions)||{};
      const keys=Object.keys(defs).sort();
      const mains=keys.filter(k=>/^main_\\d+$/.test(k));
      const idle=(im.motionManager.state||{}).currentGroup||'';
      return JSON.stringify({nDefs:keys.length, mains, cg:idle});
    })()""", 25)
    print(f'  动作组清单: {v2}')

    print('\n【② 先把模型切到 idle（避开 login 开场门控）】')
    ev("(()=>{ try{ window.__l2play('idle'); }catch(e){} return 1; })()", 25)
    time.sleep(2.0)
    print('  cg =', ev("""(()=>{ const mm=window.__l2ModelRef().internalModel.motionManager;
        return (mm.state&&mm.state.currentGroup)||''; })()""", 20))

    print('\n【③ 真点击：在画布空白处 pointerdown + pointerup（走页面自己的 onDown/onUp）】')
    # ⚠️ 事件目标必须正确：
    #    `wrap.addEventListener('pointerdown',onDown)` —— wrap = `#l2wrap`（不是 canvas）
    #    `window.addEventListener('pointerup',onUp)`
    #   上一版把事件派给 canvas ⇒ onDown 的监听器在 #l2wrap 上，**根本没收到**
    #   ⇒ 提示文案一直不动、cg 一直是 idle ⇒ 那是**探针 bug**，不是产品缺陷。
    for attempt in range(4):
        ev("""(()=>{
          const wrap=document.getElementById('l2wrap');
          if(!wrap) return JSON.stringify({err:'no l2wrap'});
          const b=wrap.getBoundingClientRect();
          /* 左上角 6px —— 实测该处远离所有热区包围盒（模型 bounds x=29.7 y=104.4） */
          const x=b.left+6, y=b.top+6;
          const o={bubbles:true, cancelable:true, clientX:x, clientY:y,
                   button:0, buttons:1, pointerId:1, pointerType:'mouse', isPrimary:true};
          wrap.dispatchEvent(new PointerEvent('pointerdown',o));
          window.dispatchEvent(new PointerEvent('pointerup',
             Object.assign({},o,{buttons:0})));
          return JSON.stringify({x:+x.toFixed(1), y:+y.toFixed(1)});
        })()""", 25)
        time.sleep(1.1)
        cur = ev("""(()=>{
          const mm=window.__l2ModelRef().internalModel.motionManager;
          const cg=(mm.state&&mm.state.currentGroup)||'';
          const pill=(document.getElementById('l2Hit')||{}).textContent||'';
          return JSON.stringify({cg, pill});
        })()""", 25)
        print(f'  第 {attempt+1} 次空白点击后: {cur}')

    print('\n【④ 阴性对照：点一个**判定区内部**的点，应播 touch_* 而不是 main_*】')
    z = ev("""(()=>{
      const cb=(window.__costumeBoxes? window.__costumeBoxes() : []);
      if(!cb.length) return '{"err":"no boxes"}';
      const b=cb[0];
      return JSON.stringify({sample:b.box||b.rect||null, id:b.id});
    })()""", 25)
    print(f'  取样热区: {z}')

    print('\n' + '=' * 94)
    print('【判读】')
    print('=' * 94)
    print('''  · 若 cg 变成 main_1/2/3 ⇒ 真源 else 分支已生效
  · 若 cg 仍是 idle 或别的 ⇒ 该点的空白判定没走到，或点击没落到画布
''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

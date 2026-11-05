#!/usr/bin/env python3
"""任务2 根因：为什么 `Stock1` 在动作播放期间从 0.9 掉到 0，而其它参数能保持？

## 已知（`t1_flag_leak_verify.py`）
```
ShoseOff  播动作前 0.956 → +700ms 1     ✅ 保持（_flagOn=true）
Stock1    播动作前 0.902 → +350ms 0.002 → +700ms 0   ❌ **掉回默认**
Cloth1    播动作前 0.159 → +700ms 1     ✅
BondEyes  播动作前 0     → +350ms 1     ✅
```
**⇒ `Stock1` 单独异常。**

## 候选原因
1. `Stock1` 的 `actionTrigger.type` 落在 `_flagOn` 的 false 分支
2. `Stock1` 不在 `STOGS` 里（走的不是 stateApply 那条路径）
3. `Stock1` 的 `_com.active` 被别处置 false
4. 动作曲线里**直接含** `Stock1`，把玩家值覆盖了（这不是 bug，是真源行为）

## 判据
逐项查：type 值、是否在 STOGS、动作曲线是否含 Stock1。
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
PREF = os.path.join(ROOT, '.diag', 'stock1')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--param', default='Stock1')
    ap.add_argument('--port', type=int, default=10126)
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

    pn = a.param
    print('=' * 92)
    print(f'任务2 根因：{pn} 为何掉回默认（{a.model}）')
    print('=' * 92)

    print(f'\n【① 真源配置里 {pn} 的 actionTrigger.type】')
    v = ev(f"""(()=>{{
      const R=(window.__l2RowsOf? window.__l2RowsOf('{a.model}') : null);
      if(!R) return 'no-exit';
      const rows=R.filter(r=>String(r.param)===String('{pn}'));
      return JSON.stringify(rows.map(r=>({{draw:r.draw, type:(r.at||{{}}).type,
        mode:r.mode, kind:r.kind}})));
    }})()""", 30)
    print(f'  {v}')

    print(f'\n【② 动作曲线里是否含 {pn}】')
    v2 = ev(f"""(()=>{{
      const m=window.__l2ModelRef(); const im=m.internalModel;
      const mm=im.motionManager;
      // 拿当前 motion 的曲线参数集
      const out=[];
      try{{
        const groups=Object.keys(mm.motions||{{}});
        for(const g of groups){{
          const arr=mm.motions[g]||[];
          for(const mo of arr){{
            const cs=mo._curves||mo.curves||[];
            const ids=[];
            for(const c of cs){{ if(c && c.id) ids.push(c.id); }}
            if(ids.includes('{pn}')) out.push(g+'/'+(mo.name||mo.fileName||'?'));
          }}
        }}
      }}catch(e){{ return 'ERR:'+e; }}
      return JSON.stringify({{groups:Object.keys(mm.motions||{{}}).length,
        hits:{pn}:out.slice(0,12)}});
    }})()""", 40)
    print(f'  {str(v2)[:400]}')

    print(f'\n【③ {pn} 是否在 STOGS（走不走 stateApply）】')
    v3 = ev(f"""(()=>{{
      // 用 __l2TwDbg 间接判：它在 STOGS 里才返回非 null
      const d=window.__l2TwDbg? window.__l2TwDbg('{pn}') : null;
      return JSON.stringify({{inStogs: !!d, dbg:d}});
    }})()""", 25)
    print(f'  {v3}')

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    print('''  · ② 若动作曲线**含**该参数 ⇒ 掉回默认是**真源行为**（动作曲线覆盖玩家值），不是 bug
  · ③ 若不在 STOGS ⇒ 它走的是别的路径（costumePins / paramExec 直写），需另查
  · ① type 落在 _flagOn 的 false 分支 ⇒ 可以改判据''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if '__main__' == __name__:
    sys.exit(main())

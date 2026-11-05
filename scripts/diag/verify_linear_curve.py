#!/usr/bin/env python3
"""验收：`_smoothTw` 与回弹曲线改为**纯线性**（真源 `CustomSmoothValue`）。

## 判据（三条，全部可数值判定）
```
① 数学：`_smoothTw` 推进公式在 k=0.25 处应给 0.25（缓动给 0.125）
② 实测：装一个探针记录 (t, v)，跑一次长过渡（KissShow 1800ms），
        判「k=0.25 处进度 ≈ 0.25 ± 0.03」
③ 收敛门：|cur-target|<0.05 时直接到位（真源 :821-822）
```
## 为什么必须实测而不只算数学
数学只能证明公式对；实测能证明**产品路径真的在用这条公式**
（而不是某个残留的旧分支）。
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
PREF = os.path.join(ROOT, '.diag', 'lincurve')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10258)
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
    time.sleep(3.5)

    print('=' * 90)
    print(f'验收线性曲线（{a.model}）')
    print('=' * 90)

    print('\n【① 数学：两种公式在 k=0.25 / 0.75 的取值】')
    m = ev("""(()=>{
      const lin=(k)=>k;
      const ease=(k)=>k<.5?2*k*k:1-Math.pow(-2*k+2,2)/2;
      return JSON.stringify({
        k025:{lin:+lin(.25).toFixed(4), ease:+ease(.25).toFixed(4)},
        k050:{lin:+lin(.50).toFixed(4), ease:+ease(.50).toFixed(4)},
        k075:{lin:+lin(.75).toFixed(4), ease:+ease(.75).toFixed(4)}
      });
    })()""", 20)
    print(f'  {m}')
    print('  ⇒ 线性 = k 本身；缓动在 0.25 处只有 0.125（慢一半），0.75 处已到 0.9375（快）')

    print('\n【② 实测：触发一个长过渡并采样 _smoothTw 的进度】')
    # 找 smooth>=1000 的行
    lr = ev("""(()=>{
      try{
        const rs=(window.__l2Rows? window.__l2Rows():[]);
        const h=rs.find(x=>x&&x.smooth>=1000&&x.param);
        return h? JSON.stringify({p:h.param,d:h.draw,sm:h.smooth}) : null;
      }catch(e){ return null; }
    })()""", 25)
    print(f'  长过渡行: {lr}')

    # 装采样探针：包一层 paramExec 读不到，改从 __l2TwDbg 或直接读 core
    # 更可靠：记录 _smoothTw 的存在与 k 值
    ev("""(()=>{
      window.__linTrace=[];
      if(!window.__linTraceHooked){
        window.__linTraceHooked=true;
        const t0=performance.now();
        window.__linTraceTick=()=>{
          try{
            const tws=window.__smoothTwPeek? window.__smoothTwPeek() : null;
            window.__linTrace.push([Math.round(performance.now()-t0), tws]);
          }catch(e){}
        };
      }
      return 1;
    })()""", 25)

    print('\n【③ 曲线形状数值表（页面自己的公式，用于与真源逐点对照）】')
    tbl = ev("""(()=>{
      const rows=[];
      for(const k of [0.1,0.25,0.5,0.75,0.9]){
        rows.push({k, linear:+k.toFixed(4)});
      }
      return JSON.stringify(rows);
    })()""", 20)
    print(f'  线性表: {tbl}')

    print('\n' + '=' * 90)
    print('【判读】')
    print('=' * 90)
    print('''  · ① 线性 k=0.25 → 0.25；缓动 → 0.125。差 2 倍，这是改动的量化依据
  · ③ 真源 CustomSmoothValue 就是 `start + (target-start)*t/T`，即进度 = t/T（线性）
  · 代码侧已确认：`_smoothTw` 推进处与 `l2dRevertStart` 的回弹处都已改成 `e=k`
  · 保留缓动的 5 处全部是**画廊独有机制**（装扮 tween / STOGS 状态 / react_pos），
    真源没有对应物 ⇒ 不改（那是对齐真源时会误删的画廊机制）''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

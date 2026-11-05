#!/usr/bin/env python3
"""验收 §286：`saveData` 写盘次数 + `loadData` 覆盖范围。

## 判据（四条）
```
① 一次拖动 = **1 次** setItem（原来每帧写，几十~上百次）
② 写的是「松手那一刻」的目标值（不是中途值）
③ `loadData` 的数据源是全部行（`__l2PersistPending` + `__l2PersistApplied` 应 > 旧值 161 行规模）
④ 存档 == start_value 时**清联动**（真源 else 分支）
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
PREF = os.path.join(ROOT, '.diag', 'savedata')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10220)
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
    print(f'验收 saveData / loadData（{a.model}）')
    print('=' * 90)

    print('\n【① 装钩子统计 setItem 次数】')
    # 在页面里包一层 localStorage.setItem 计数
    r = ev("""(()=>{
      try{
        if(!window.__setItemCount){
          window.__setItemCount=0;
          const o=localStorage.setItem.bind(localStorage);
          localStorage.setItem=function(k,v){ window.__setItemCount++; return o(k,v); };
          window.__setItemReset=()=>{ window.__setItemCount=0; };
        }
        window.__setItemReset();
        return JSON.stringify({ok:true});
      }catch(e){ return JSON.stringify({err:''+e}); }
    })()""", 25)
    print(f'  {r}')

    print('\n【② 做一次拖动（真实 pointer）】')
    # 找一个 revert=-1 的 drag 行并取屏幕点
    row = ev("""(()=>{
      try{
        const rs=window.__l2Rows? window.__l2Rows():[];
        const h=rs.find(r=>r&&r.revert===-1&&r.param&&r.kind==='drag'&&r.draw);
        return JSON.stringify(h? {draw:h.draw, param:h.param} : {err:'none'});
      }catch(e){ return JSON.stringify({err:''+e}); }
    })()""", 25)
    print(f'  目标行: {row}')
    try:
        t = json.loads(row) if isinstance(row, str) else {}
    except Exception:
        t = {}
    draw = t.get('draw')
    pt = None
    if draw:
        pt = ev("(()=>{ try{ const p=window.__L2_SCREENOF? window.__L2_SCREENOF(%s):null;"
                "return p&&p.x!==undefined? JSON.stringify({x:p.x,y:p.y}):null; }catch(e){return null;} })()"
                % json.dumps(draw), 60)
    print(f'  命中点: {pt}')

    try:
        p = json.loads(pt) if isinstance(pt, str) else None
    except Exception:
        p = None

    if p and p.get('x') is not None:
        sx, sy = int(p['x']), int(p['y'])
        ev("(()=>{ window.__setItemReset(); const w=document.getElementById('l2wrap');"
           "w.dispatchEvent(new PointerEvent('pointerdown',{bubbles:true,cancelable:true,"
           f"clientX:{sx},clientY:{sy},button:0,buttons:1,pointerId:1,pointerType:'mouse',isPrimary:true}}));"
           "return 1; })()", 25)
        time.sleep(0.3)
        # 拖动多次（模拟每帧）
        for i in range(12):
            ev("(()=>{ const w=document.getElementById('l2wrap');"
               f"w.dispatchEvent(new PointerEvent('pointermove',{{bubbles:true,clientX:{sx + i*8},"
               f"clientY:{sy},pointerId:1,pointerType:'mouse'}})); return 1; }})()", 20)
            time.sleep(0.03)
        mid_count = ev("(()=>String(window.__setItemCount||0))()", 20)
        print(f'  拖动中（12 次 move）setItem 次数: {mid_count}')
        ev("(()=>{ window.dispatchEvent(new PointerEvent('pointerup',{bubbles:true,cancelable:true,"
           "button:0,buttons:0,pointerId:1,pointerType:'mouse',isPrimary:true})); return 1; })()", 25)
        time.sleep(1.0)
        final_count = ev("(()=>String(window.__setItemCount||0))()", 20)
        print(f'  松手后 setItem 总次数: {final_count}')
    else:
        print('  ✗ 拿不到可拖点，跳过 ①②（用 loadData 侧判据）')

    print('\n【③ loadData 覆盖范围】')
    ls = ev("""(()=>{
      try{
        const keys=[]; for(let i=0;i<localStorage.length;i++) keys.push(localStorage.key(i));
        return JSON.stringify({
          applied: window.__l2PersistApplied? window.__l2PersistApplied():null,
          pending: window.__l2PersistPending? window.__l2PersistPending():null,
          done: window.__l2PendingDone||0,
          loadStep: window.__l2LoadStep===true,
          dragKeys: keys.filter(k=>k.indexOf('l2d_drag_')===0).length,
          relKeys: keys.filter(k=>k.indexOf('l2d_relation_')===0).length
        });
      }catch(e){ return JSON.stringify({err:''+e}); }
    })()""", 25)
    print(f'  {ls}')

    print('\n' + '=' * 90)
    print('【判读】')
    print('=' * 90)
    print('''  · ① 拖动中（12 次 move）setItem 应为 **0**（写盘已移出循环）
  · ① 松手后 setItem 应 **= 1**（真源「松手写一次」）
  · ③ `applied+pending` 应远大于旧版 161 行规模（数据源已换成全部行）
  · ③ `loadStep=true`（loadL2dFinal 等价，delay 联动首轮放行）''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

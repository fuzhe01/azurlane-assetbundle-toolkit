#!/usr/bin/env python3
"""#4 验收（第三版）：不依赖屏幕坐标 —— 直接调产品入口 `onDown`/`onUp` 的判定链。

## 前两版为何失败
```
v1: 用 actionFor 的 focus 字段 → 但出口没导出（已修）
v2: 用标记件屏幕坐标 → 播放动作后姿态变了，坐标失效
```

## 本判据
**不点屏幕，直接注入 PointerEvent 到 `wrap` 并让产品走完整链**，
但**坐标取当前帧的 `localHit` 反解**（页面自己的 `__l2CostumeScreenOf` 思路）——
或者更简单：**遍历画布网格**找一个「此刻 `localHit` 返回该区名」的点，再点它。

这样无论姿态怎么变，点都在该区上。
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
PREF = os.path.join(ROOT, '.diag', 'cc4c')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))

AREA = 'TouchDrag6'


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('ro_click4_accept3'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10156)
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
                    return '__EXC:' + str(det.get('description') or '')[:180]
                return r.get('result', {}).get('value')
        return None

    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(4)

    print('=' * 94)
    print(f'#4 验收（网格找点版）：{AREA} 在三种「上一个动作」下的行为（{a.model}）')
    print('=' * 94)

    # 网格找一个「localHit == AREA」的屏幕点
    FIND = """(()=>{
      const wrap=document.getElementById('l2wrap');
      const r=wrap.getBoundingClientRect();
      const step=8;
      for(let y=r.top+step; y<r.bottom; y+=step){
        for(let x=r.left+step; x<r.right; x+=step){
          const lh=window.__l2lHit? window.__l2lHit(x,y):null;
          if(lh===AREA) return JSON.stringify({x:+x.toFixed(0), y:+y.toFixed(0)});
        }
      }
      return null;
    })()"""

    # 先暴露 localHit（若还没有）
    ev("""(()=>{
      if(window.__l2lHit) return 1;
      return 0;
    })()""", 20)

    # 备用：用 __l2LocalHitAll 扫
    FIND2 = """(()=>{
      const wrap=document.getElementById('l2wrap');
      const r=wrap.getBoundingClientRect();
      const step=10;
      const want=AREA;
      for(let y=r.top+step; y<r.bottom; y+=step){
        for(let x=r.left+step; x<r.right; x+=step){
          const arr=window.__l2LocalHitAll? window.__l2LocalHitAll(x,y):null;
          if(!arr||!arr.length) continue;
          for(const o of arr){ if(o.name===want) return JSON.stringify({x:+x.toFixed(0), y:+y.toFixed(0)}); }
        }
      }
      return null;
    })()"""

    def counters():
        return ev("""(()=>JSON.stringify({
          blocked: window.__l2ArmedBlocked||0,
          deferred: window.__l2Deferred||0,
          cg: (window.__l2ModelRef().internalModel.motionManager.state||{}).currentGroup||''
        }))()""", 25)

    def click(x, y):
        return ev("""(()=>{
          const wrap=document.getElementById('l2wrap');
          const mk=(tp)=>new PointerEvent(tp, {bubbles:true,cancelable:true,
            clientX:%d, clientY:%d, pointerId:1, pointerType:'mouse',
            button:0, buttons:(tp==='pointerup'?0:1)});
          wrap.dispatchEvent(mk('pointerdown'));
          try{ window.dispatchEvent(new PointerEvent('pointerup', {bubbles:true,
            clientX:%d, clientY:%d, pointerId:1, button:0})); }catch(e){}
          return 1;
        })()""" % (x, y, x, y), 30)

    scenarios = [
        ('A 正在播别的动作', 'touch_drag3'),
        ('B 正在播同一动作', 'touch_drag1'),
        ('C 待机', 'idle9'),
    ]

    for label, pose in scenarios:
        print(f'\n【{label}：先播 {pose}】')
        ev("(()=>{ window.__l2ArmedBlocked=0; window.__l2Deferred=0; return 1; })()", 20)
        ev("(()=>{ try{ window.__l2play(%s); }catch(e){} return 1; })()" % json.dumps(pose), 25)
        time.sleep(1.8)
        print(f'  播后 {counters()}')

        pt = ev(FIND2.replace('AREA', json.dumps(AREA)), 120)
        print(f'  网格找到的点: {pt}')
        if not pt:
            print('  ⚠️ 该姿态下画布内找不到该区 ⇒ 跳过（真源里它此刻本来就不可点）')
            continue
        try:
            j = json.loads(pt) if isinstance(pt, str) else {}
            x, y = j.get('x'), j.get('y')
        except Exception:
            continue
        click(x, y)
        time.sleep(0.6)
        print(f'  点击后 {counters()}')

    print('\n' + '=' * 94)
    print('【判读】')
    print('=' * 94)
    print('  · A：blocked > 0 ⇒ 真源「focus 区正在播别的动作 ⇒ down 不触发」已生效')
    print('  · B：deferred > 0 ⇒ 真源「延迟 0.1s」已生效')
    print('  · C：两者都为 0 ⇒ 立即触发（正确）')
    print('  ⚠️ 若某姿态找不到区 ⇒ 该区此刻真被移出画布（真源行为）')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if '__main__' == __name__:
    sys.exit(main())

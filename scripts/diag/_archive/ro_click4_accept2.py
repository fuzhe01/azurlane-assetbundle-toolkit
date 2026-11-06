#!/python
"""#4 验收修正：在**标记件可见**的姿态下验四态机（前一轮选点在画布外）。

## 上一轮失败原因
`TouchDrag6` 在 `touch_drag1` / `idle` 下标记件 `vis=false`，顶点是残值（x≈-236）
⇒ 屏幕坐标 `-7381`（画布外）⇒ 点击落在页面外 ⇒ 什么都没发生 ⇒ 计数器全 0。
**这又是"探针选点"问题，不是四态机没实现。**

## 本判据
1. **先遍历姿态**，找 `TouchDrag6` 标记件 `vis=true` 且在画布内的那个姿态
2. 在那个姿态下播「别的动作」/「同一动作」，再点该区
3. 读 `__l2ArmedBlocked` / `__l2Deferred`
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
PREF = os.path.join(ROOT, '.diag', 'cc4b')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))

AREAS = ['TouchDrag6', 'TouchDrag7', 'TouchDrag19']
POSES = ['idle', 'idle9', 'login', 'home', 'mail', 'touch_drag1', 'touch_drag3',
         'touch_idle14', 'touch_idle18']


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10154)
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
    print(f'#4 验收：四态机（在标记件可见的姿态下，{a.model}）')
    print('=' * 94)

    def marker_ok(area):
        return ev("""(()=>{
          const m=window.__l2ModelRef(); const im=m.internalModel; const c=im.coreModel;
          const wrap=document.getElementById('l2wrap');
          const ppu=im.pixelsPerUnit||1;
          const cux=im.width/ppu, cuy=im.height/ppu;
          const s=m.scale? m.scale.x:1; const mx=m.x||0, my=m.y||0;
          const r=wrap.getBoundingClientRect();
          const di=c.getDrawableIndex(%s);
          if(di<0) return JSON.stringify({no:'missing'});
          let vis=null; try{ vis=!!c.getDrawableDynamicFlagIsVisible(di); }catch(e){}
          let op=null; try{ op=+c.getDrawableOpacity(di); }catch(e){}
          const p=c.getDrawableVertexPositions(di);
          if(!p||p.length<2) return JSON.stringify({vis,op});
          let sx=0,sy=0,n=0;
          for(let k=0;k+1<p.length;k+=2){ sx+=p[k]; sy+=p[k+1]; n++; }
          const Vx=sx/n, Vy=sy/n;
          const cx=r.left+mx+(Vx+cux/2)*ppu*s;
          const cy=r.top +my+(cuy/2-Vy)*ppu*s;
          const inWrap = cx>=r.left && cx<=r.right && cy>=r.top && cy<=r.bottom;
          return JSON.stringify({vis, op:+op.toFixed(2), cx:+cx.toFixed(0), cy:+cy.toFixed(0), inWrap});
        })()""" % json.dumps(area), 30)

    print(f'\n【① 找 TouchDrag6 标记件可见的姿态】')
    good = None
    for pose in POSES:
        ev("(()=>{ try{ window.__l2play(%s); }catch(e){} return 1; })()" % json.dumps(pose), 25)
        time.sleep(1.8)
        s = marker_ok('TouchDrag6')
        try:
            j = json.loads(s) if isinstance(s, str) else {}
        except Exception:
            j = {}
        print(f'  {pose:<14} vis={str(j.get("vis")):<6} op={j.get("op")}  '
              f'({j.get("cx")},{j.get("cy")}) inWrap={j.get("inWrap")}')
        if j.get('vis') and j.get('inWrap') and good is None:
            good = (pose, j.get('cx'), j.get('cy'))

    if good is None:
        print('\n  ⚠️ TouchDrag6 在所有姿态都不可见/在画布外 ⇒ 换 TouchDrag19 试')
        for pose in POSES:
            ev("(()=>{ try{ window.__l2play(%s); }catch(e){} return 1; })()" % json.dumps(pose), 25)
            time.sleep(1.8)
            s = marker_ok('TouchDrag19')
            try:
                j = json.loads(s) if isinstance(s, str) else {}
            except Exception:
                j = {}
            print(f'  {pose:<14} TD19 vis={str(j.get("vis")):<6} ({j.get("cx")},{j.get("cy")}) inWrap={j.get("inWrap")}')
            if j.get('vis') and j.get('inWrap') and good is None:
                good = (pose, j.get('cx'), j.get('cy'))
                break

    if good is None:
        print('\n  ✗ 找不到可见点，无法验收')
        ws.close()
        return 1

    pose, cx, cy = good
    area = 'TouchDrag6'
    print(f'\n【② 用姿态 {pose}，区 {area}，点 ({cx},{cy})】')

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

    # 场景 A：正在播**别的**动作
    print(f'\n【A 正在播别的动作】')
    ev("(()=>{ window.__l2ArmedBlocked=0; window.__l2Deferred=0; return 1; })()", 20)
    ev("(()=>{ try{ window.__l2play('touch_drag3'); }catch(e){} return 1; })()", 25)
    time.sleep(2.0)
    print(f'  播后 {counters()}')
    # 重新定位（姿态可能变了）
    s = marker_ok(area)
    try:
        j2 = json.loads(s) if isinstance(s, str) else {}
        cx2, cy2 = j2.get('cx'), j2.get('cy')
    except Exception:
        cx2, cy2 = cx, cy
    print(f'  区位置 {s}')
    if cx2 is not None and j2.get('inWrap'):
        click(cx2, cy2)
        time.sleep(0.5)
        print(f'  点击后 {counters()}')
    else:
        print('  ⚠️ 该姿态下区不可见/在画布外，跳过')

    # 场景 B：正在播**同一**动作
    print(f'\n【B 正在播同一动作（touch_drag1，TouchDrag6 的动作）】')
    ev("(()=>{ window.__l2ArmedBlocked=0; window.__l2Deferred=0; return 1; })()", 20)
    ev("(()=>{ try{ window.__l2play('touch_drag1'); }catch(e){} return 1; })()", 25)
    time.sleep(1.2)
    print(f'  播后 {counters()}')
    s = marker_ok(area)
    try:
        j3 = json.loads(s) if isinstance(s, str) else {}
        cx3, cy3 = j3.get('cx'), j3.get('cy')
    except Exception:
        cx3, cy3 = cx, cy
    print(f'  区位置 {s}')
    if cx3 is not None and j3.get('inWrap'):
        click(cx3, cy3)
        time.sleep(0.5)
        print(f'  点击后（应立即 deferred）{counters()}')
    else:
        print('  ⚠️ 跳过')

    print('\n' + '=' * 94)
    print('【判读】')
    print('')
    print('  · A：blocked 增加 ⇒ 真源「focus 区正在播别的动作 ⇒ down 分支不触发」已生效')
    print('  · B：deferred 增加 ⇒ 真源「延迟 0.1s」已生效')
    print('  · 两者都为 0 ⇒ 四态机仍未走到，需查 actionFor 的 focus 是否 true')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if '__main__' == __name__:
    sys.exit(main())

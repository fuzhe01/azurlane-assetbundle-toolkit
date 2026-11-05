#!/usr/bin/env python3
"""验收 §290 完整：三个事件通道（1=PLAY / 2=DRAG_CLICK / 3=CHANGE_IDLE）都真的能发。

## 判据
```
① 通道 1（动作播放）：播一个动作 ⇒ `__l2ListenerApplied` 递增（若该模型有 type=1 的 listener 行）
② 通道 2（点击）：点击命中 ⇒ 递增（已有）
③ 通道 3（idle 变化）：切待机变体 ⇒ 递增
④ 阴性：无 listener 行的模型 ⇒ 不递增（不误报）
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
PREF = os.path.join(ROOT, '.diag', 'ch3')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='suweiaitongmeng_3')
    ap.add_argument('--port', type=int, default=10278)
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

    print('=' * 88)
    print(f'验收三通道（{a.model}）')
    print('=' * 88)

    print('\n【① 数据面：该模型各通道的 listener 行数】')
    d = ev("""(()=>{
      try{
        const rs=(window.__l2Rows? window.__l2Rows():[]);
        const c={1:0,2:0,3:0};
        for(const x of rs){ const ld=x&&x.listener_data;
          if(ld && typeof ld.type!=='undefined'){ c[ld.type]=(c[ld.type]||0)+1; } }
        const t7=rs.filter(x=>x&&x.type===7).length;
        return JSON.stringify({total:rs.length, type7:t7, byListenerType:c});
      }catch(e){ return JSON.stringify({err:''+e}); }
    })()""", 25)
    print(f'  {d}')

    print('\n【② 通道 1（动作播放）：播一个动作，看 applied 是否递增】')
    ev("(()=>{ window.__l2ListenerApplied=0; return 1; })()", 20)
    # 找该模型一个存在的动作组
    grp = ev("""(()=>{
      try{
        const m=window.__l2ModelRef().internalModel;
        const defs=Object.keys(m.motionManager.definitions||{});
        const pick=defs.find(g=>/touch_drag/i.test(g)) || defs.find(g=>!/idle/.test(g)) || defs[0];
        return pick||null;
      }catch(e){ return null; }
    })()""", 25)
    print(f'  播 {grp}')
    if grp:
        ev("(()=>{ try{ window.__l2play(%s); }catch(e){} return 1; })()" % json.dumps(grp), 25)
        time.sleep(1.6)
        n1 = ev("(()=>String(window.__l2ListenerApplied||0))()", 20)
        print(f'  通道1 applied = {n1}')

    print('\n【③ 通道 3（idle 变化）：切待机变体，看 applied 是否递增】')
    ev("(()=>{ window.__l2ListenerApplied=0; return 1; })()", 20)
    ev("(()=>{ try{ window.__l2play('idle9'); }catch(e){} return 1; })()", 25)
    time.sleep(1.6)
    n3 = ev("(()=>String(window.__l2ListenerApplied||0))()", 20)
    print(f'  通道3 applied = {n3}')

    print('\n【④ 通道 2（点击）：走 __l2FireTrigger】')
    ev("(()=>{ window.__l2ListenerApplied=0; return 1; })()", 20)
    zone = ev("""(()=>{
      try{
        const rs=(window.__l2Rows? window.__l2Rows():[]);
        const h=rs.find(x=>x&&x.draw&&x.action);
        return h? String(h.draw) : null;
      }catch(e){ return null; }
    })()""", 25)
    print(f'  点击区 {zone}')
    if zone:
        ev("(()=>{ try{ window.__l2FireTrigger(%s); }catch(e){} return 1; })()"
           % json.dumps(str(zone)), 25)
        time.sleep(1.0)
    n2 = ev("(()=>String(window.__l2ListenerApplied||0))()", 20)
    print(f'  通道2 applied = {n2}')

    print('\n' + '=' * 88)
    print('【判读】')
    print('=' * 88)
    print('''  · ① byListenerType 应反映该模型的真实分布
  · ②③ 有对应 listener 行时 applied 应 > 0；为 0 且该通道无行属正常（需看 ① 的分布）
  · 关键：不再是「只有通道 2 能发」''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

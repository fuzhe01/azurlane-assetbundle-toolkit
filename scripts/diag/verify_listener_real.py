#!/usr/bin/env python3
"""验收 §290：用**真实可命中样本**验证 `_listenerApplyFor`。

## 为什么之前的验收全红
我挑的样本（`suweiaitongmeng_3`）里，`change` 的**名字与任何 ctx 都不相交**，
所以 `applied=0` 是**正确行为**，不是缺陷 —— 是我测试用例构造错了。

## 正确样本（本轮实测找出的）
```
模型 aersasi_3 / 行 param=None / action=touch_drag1 / type=2
  listener_data = {type:1, change:[[1, ["touch_drag1"], 1]]}
  ⇒ 通道 1（PLAY）、mode=1（相对 +1）、名字 touch_drag1
  ⇒ 播 `touch_drag1` 时，应把目标参数写成 start_value + 1
  ⇒ 目标参数 = ? （param 为空，需从 state_sets 键取：`state_sets={"touch_drag1":1}`
     ⇒ 目标参数就是 `touch_drag1` 本身）
```
## 判据
```
① 产品路径：播 touch_drag1 ⇒ `__l2ListenerApplied` > 0
② commit 采样 touch_drag1 ⇒ 值应 = start_value + 1
③ 阴性：播一个 change 里没有的动作 ⇒ applied = 0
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
PREF = os.path.join(ROOT, '.diag', 'ldreal')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='aersasi_3')
    ap.add_argument('--port', type=int, default=10282)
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
    print(f'验收 type=7 listener（真实样本，{a.model}）')
    print('=' * 90)

    print('\n【① 数据面：找出「change 名字与 action 一致」的行】')
    d = ev("""(()=>{
      try{
        const rs=(window.__l2Rows? window.__l2Rows():[]);
        const out=[];
        for(const x of rs){
          const ld=x&&x.listener_data;
          if(!ld||!ld.change) continue;
          for(const ent of ld.change){
            const nm=(ent[1]||[]).map(String);
            if(x.action && nm.indexOf(String(x.action))>=0){
              out.push({param:x.param, action:x.action, type:x.type,
                ldType:ld.type, mode:ent[0], names:nm, val:ent[2],
                ss:x.state_sets});
            }
          }
        }
        return JSON.stringify(out.slice(0,4));
      }catch(e){ return 'ERR:'+e; }
    })()""", 30)
    print(f'  {str(d)[:500]}')
    try:
        rows = json.loads(d) if isinstance(d, str) else []
    except Exception:
        rows = []
    if not rows:
        print('  ✗ 该模型无「名字与 action 一致」的行')
        ws.close()
        return 3

    r0 = rows[0]
    actName = r0['action']
    ldType = r0['ldType']
    tgtKey = list((r0.get('ss') or {}).keys())[0] if r0.get('ss') else r0['param']
    print(f'  采用: action={actName} ldType={ldType} mode={r0["mode"]} val={r0["val"]} 目标参数={tgtKey}')

    print('\n【② 产品路径：播该动作，看 applied 是否递增】')
    ev("(()=>{ window.__l2ListenerApplied=0; return 1; })()", 20)
    ev("(()=>{ window.__l2CommitWatch=new Set([%s]); window.__l2CommitLast=null; return 1; })()"
       % json.dumps(str(tgtKey)), 20)
    ev("(()=>{ try{ window.__l2play(%s); }catch(e){} return 1; })()" % json.dumps(actName), 25)
    time.sleep(1.8)
    n1 = ev("(()=>String(window.__l2ListenerApplied||0))()", 20)
    cm = ev("(()=>JSON.stringify(window.__l2CommitLast||null))()", 25)
    print(f'  applied = {n1}    commit = {cm}')

    print('\n【③ 阴性：播一个 change 里没有的动作】')
    negAct = ev("""(()=>{
      try{
        const rs=(window.__l2Rows? window.__l2Rows():[]);
        const allLD=new Set();
        for(const x of rs){ const ld=x&&x.listener_data;
          if(ld&&ld.change) for(const e of ld.change) for(const n of (e[1]||[])) allLD.add(String(n)); }
        const m=window.__l2ModelRef().internalModel;
        const defs=Object.keys(m.motionManager.definitions||{});
        const pick=defs.find(g=>!allLD.has(g));
        return pick||null;
      }catch(e){ return null; }
    })()""", 25)
    print(f'  阴性动作: {negAct}')
    if negAct:
        ev("(()=>{ window.__l2ListenerApplied=0; return 1; })()", 20)
        ev("(()=>{ try{ window.__l2play(%s); }catch(e){} return 1; })()" % json.dumps(negAct), 25)
        time.sleep(1.8)
        n2 = ev("(()=>String(window.__l2ListenerApplied||0))()", 20)
        print(f'  applied = {n2}（期望 0）')

    print('\n' + '=' * 90)
    print('【判读】')
    print('=' * 90)
    print('''  · ② 播 change 里有的动作 ⇒ applied > 0，且 commit 能读到目标参数
  · ③ 播 change 里没有的动作 ⇒ applied = 0（**阴性必须有区分力**）''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

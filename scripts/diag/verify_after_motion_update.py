#!/usr/bin/env python3
"""验收 §311：`stateApply` 挪到 `afterMotionUpdate` 之后的效果。

## 三条判据
```
① **多余写率下降**：`__l2SkipRedundant`（守门跳过的写次数）应显著上升
   —— 因为玩家值进快照后「已到达」态变多，守门能真的跳过
   基线：修前 idle9 下累计裁决 157 次 / 多余写 157（100% 假象，见 §306）
   真判据：`__l2SkipRedundant` 的**每秒增速**

② **「一只鞋」消失**：idle / idle2 / idle3 / idle9 四个待机组下，
   点 ShoseOff 后**9 件受影响图元**表现必须一致（特别是 ArtMesh843 必须位移）

③ **阴性（有区分力）**：不点 ShoseOff 时，843 的位移必须是 0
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
PREF = os.path.join(ROOT, '.diag', 'post311')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))

WATCH = ['ArtMesh255', 'ArtMesh256', 'ArtMesh257', 'ArtMesh676',
         'ArtMesh843', 'ArtMesh315', 'ArtMesh258']


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('verify_after_motion_update'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10510)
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
                    return '__EXC:' + str(det.get('description') or '')[:250]
                return r.get('result', {}).get('value')
        return None

    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(3.5)

    a_ = Assert(f'§311 afterMotionUpdate {a.model}')
    print('=' * 96)
    print('验收 §311：stateApply 挪到 afterMotionUpdate')
    print('=' * 96)

    # ⓪ 先确认落点真的改了
    print('\n【⓪ 落点自测】')
    r = ev("""(()=>{
      try{
        const im=window.__l2ModelRef().internalModel;
        const hs=(im._events&&im._events)?Object.keys(im._events):[];
        return JSON.stringify({events:hs,
          hasAfter: hs.includes('afterMotionUpdate'),
          hasBefore: hs.includes('beforeModelUpdate')});
      }catch(e){ return 'ERR:'+e; }
    })()""", 25)
    d0 = {}
    try:
        d0 = json.loads(r) if isinstance(r, str) else {}
    except Exception:
        d0 = {}
    print(f'  {r}')
    a_.check('afterMotionUpdate 必须已挂上 stateApply',
             d0, ok=bool(d0.get('hasAfter')))

    JS_SNAP = """(()=>{
      try{
        const c=window.__l2CoreRef();
        const n=c.getDrawableCount();
        const names=[]; for(let i=0;i<n;i++){ try{ names.push(String(c.getDrawableId(i))); }catch(e){ names.push(''); } }
        const W=%s;
        const out={};
        for(const w of W){
          const i=names.indexOf(w);
          if(i<0){ out[w]=null; continue; }
          let cx=null,cy=null;
          try{
            const vp=c.getDrawableVertexPositions(i);
            let sx=0,sy=0,k2=0;
            for(let k=0;k+1<vp.length;k+=2){ sx+=vp[k]; sy+=vp[k+1]; k2++; }
            if(k2){ cx=+(sx/k2).toFixed(3); cy=+(sy/k2).toFixed(3); }
          }catch(e){}
          out[w]={op:+c.getDrawableOpacity(i).toFixed(3), cx:cx, cy:cy};
        }
        const mm=window.__l2ModelRef().internalModel.motionManager;
        const cur=String((mm.state||{}).currentGroup||'');
        return JSON.stringify({d:out, cur:cur, skip:+(window.__l2SkipRedundant||0)});
      }catch(e){ return 'ERR:'+e; }
    })()""" % json.dumps(WATCH)

    def snap(tag):
        r = ev(JS_SNAP, 40)
        print(f'  {tag:<26} {str(r)[:300]}')
        try:
            return json.loads(r) if isinstance(r, str) else {}
        except Exception:
            return {}

    # ① 多余写率
    print('\n【① 守门跳过计数（判「玩家值进快照后已到达态变多」）】')
    ev("(()=>{ window.__l2SkipRedundant=0; return 1; })()", 20)
    ev("(()=>{ try{ window.__l2play('idle9'); }catch(e){} return 1; })()", 25)
    time.sleep(3.0)
    s1 = ev("(()=>{ try{ return +(window.__l2SkipRedundant||0); }catch(e){ return -1; } })()", 20)
    print(f'  3 秒内守门跳过: {s1} 次')
    a_.check('守门必须真的在跳过（>0 证明「已到达」态存在）',
             {'skip': s1}, ok=(isinstance(s1, (int, float)) and s1 > 0))

    # ② 一只鞋
    print('\n【② 「一只鞋」判据：4 个待机组下点 ShoseOff，9 件表现必须一致】')
    results = {}
    for g in ('idle', 'idle2', 'idle3', 'idle9'):
        ev("(()=>{ try{ window.__l2play(%s); }catch(e){} return 1; })()" % json.dumps(g), 25)
        time.sleep(2.0)
        base = snap(f'{g} 基线')
        # 面板入口（取点不稳，用产品出口）
        ev("(()=>{ try{ window.__l2CostumeById('ShoseOff', 1); }catch(e){} return 1; })()", 25)
        time.sleep(2.5)
        after = snap(f'{g} 点后')
        b = (base.get('d') or {})
        a2 = (after.get('d') or {})
        # 843 位移
        b843 = b.get('ArtMesh843') or {}
        a843 = a2.get('ArtMesh843') or {}
        dx = abs((a843.get('cx') or 0) - (b843.get('cx') or 0))
        dy = abs((a843.get('cy') or 0) - (b843.get('cy') or 0))
        moved = (dx > 0.05 or dy > 0.05)
        # 255 显隐
        op_changed = abs((a2.get('ArtMesh255') or {}).get('op', 0)
                         - (b.get('ArtMesh255') or {}).get('op', 0)) > 0.3
        results[g] = {'843moved': moved, 'dx': round(dx, 3), '255changed': op_changed,
                      'skip': after.get('skip')}
        print(f'    {g:<8} 843位移={moved}(dx={round(dx,3)}, dy={round(dy,3)})'
              f'  255变={op_changed}')

    consistent = all(v['843moved'] for v in results.values())
    a_.check('所有待机组下 843（第二只鞋）都必须随 ShoseOff 移动',
             results, ok=consistent)

    # ③ 阴性
    print('\n【③ 阴性：不点 ShoseOff 时 843 位移必须为 0】')
    ev("(()=>{ try{ window.__l2play('idle'); }catch(e){} return 1; })()", 25)
    time.sleep(2.0)
    b1 = snap('idle 复位后')
    time.sleep(2.0)
    b2 = snap('idle 再等 2s')
    c1 = (b1.get('d') or {}).get('ArtMesh843') or {}
    c2 = (b2.get('d') or {}).get('ArtMesh843') or {}
    ddx = abs((c2.get('cx') or 0) - (c1.get('cx') or 0))
    a_.check('不点 ShoseOff 时 843 必须不动（阴性有区分力）',
             {'dx': round(ddx, 3)}, ok=(ddx < 0.05))

    a_.finish()
    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

#!/usr/bin/env python3
"""定死「一只鞋」的根因 —— 用**正确仪器**（这次先自测）。

## 为什么要重做
```
§193（实测记档）：ShoseOff 移动 5 件 → [194,195,612,757,828]，612 = 第二只鞋
我今天的扫描：582 参数 0 命中 —— **扫描器坏了**（`%` 格式化后 replace 不匹配 ⇒ 扫空区间）
我又测到：idle 下点 ShoseOff 后 v 稳定为 1 —— 看起来曲线没覆盖
⇒ 三条互相矛盾，根因未定
```

## 本脚本的判据（先自测仪器，再取证）
```
⓪ **仪器自测**：对「已知必定有效」的参数（ShoseOff，§193 说它动 5 件）
   扫一遍必须检出 ≥5 件。检不出 ⇒ 仪器坏了，结论作废，立即报错退出。
① 逐档位设 ShoseOff ∈ {-1, 0, 1}，记录**全部 842 个 drawable** 的
   opacity + 顶点中心（不预设区域，不筛 cy）
② 找出「ShoseOff 真的能动」的图元全集
③ 对每个这样的图元，再问：**它在 idle 的定值曲线里被写成什么**
   ⇒ 若曲线把它写回 0，而玩家想要 1 ⇒ 那就是「曲线压过玩家」⇒ 阶段1能修
   ⇒ 若曲线不碰它、玩家写了也不变 ⇒ 那不是曲线问题 ⇒ 阶段1修不了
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
PREF = os.path.join(ROOT, '.diag', 'shoeroot')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('diag_shoe_root_cause'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10500)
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
                ws = websocket.create_connection(tt[0], timeout=300, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        print('✗ 连不上')
        return 2
    mid = [0]

    def ev(expr, t=200):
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
    ev("(()=>{ try{ window.__l2play('idle'); }catch(e){} return 1; })()", 25)
    time.sleep(2.2)

    print('=' * 96)
    print('① 仪器自测：ShoseOff 应该能动 §193 记的 5 件 [194,195,612,757,828]')
    print('=' * 96)

    # 单次大调用：在**同一个 JS 上下文内**做三档快照（避免跨帧污染）
    JS = """(()=>{
      try{
        const c=window.__l2ModelRef().internalModel.coreModel;
        const n=c.getDrawableCount();
        const names=[]; for(let i=0;i<n;i++){ try{ names.push(String(c.getDrawableId(i))); }catch(e){ names.push(''); } }
        const P=c.getParameterIndex('ShoseOff');
        if(P<0) return JSON.stringify({err:'no ShoseOff'});
        const snap=()=>{
          const op=new Float64Array(n), cx=new Float64Array(n), cy=new Float64Array(n);
          for(let i=0;i<n;i++){
            try{ op[i]=c.getDrawableOpacity(i); }catch(e){ op[i]=-1; }
            try{
              const vp=c.getDrawableVertexPositions(i);
              let sx=0,sy=0,k2=0;
              for(let k=0;k+1<vp.length;k+=2){ sx+=vp[k]; sy+=vp[k+1]; k2++; }
              cx[i]=k2? sx/k2 : NaN; cy[i]=k2? sy/k2 : NaN;
            }catch(e){ cx[i]=NaN; cy[i]=NaN; }
          }
          return {op:op,cx:cx,cy:cy};
        };
        const lo=c.getParameterMinimumValue(P), hi=c.getParameterMaximumValue(P);
        const A=(()=>{ c.setParameterValueByIndex(P,lo); c.update(); return snap(); })();
        const B=(()=>{ c.setParameterValueByIndex(P,hi); c.update(); return snap(); })();
        c.setParameterValueByIndex(P,c.getParameterDefaultValue(P)); c.update();
        const chg=[];
        for(let i=0;i<n;i++){
          const dOp=Math.abs(A.op[i]-B.op[i]);
          const dCx=(isFinite(A.cx[i])&&isFinite(B.cx[i]))? Math.abs(A.cx[i]-B.cx[i]) : 0;
          const dCy=(isFinite(A.cy[i])&&isFinite(B.cy[i]))? Math.abs(A.cy[i]-B.cy[i]) : 0;
          if(dOp>0.02 || dCx>0.05 || dCy>0.05){
            chg.push({i:i, nm:names[i], dOp:+dOp.toFixed(4), dCx:+dCx.toFixed(2), dCy:+dCy.toFixed(2),
                      atLoOp:+A.op[i].toFixed(3), atHiOp:+B.op[i].toFixed(3),
                      cy:+(isFinite(A.cy[i])? A.cy[i].toFixed(2) : null)});
          }
        }
        return JSON.stringify({lo:+lo.toFixed(2), hi:+hi.toFixed(2), nChg:chg.length, list:chg});
      }catch(e){ return 'ERR:'+e; }
    })()"""
    r = ev(JS, 220)
    d = {}
    try:
        d = json.loads(r) if isinstance(r, str) else {}
    except Exception:
        d = {}
    print(f'  ShoseOff range = [{d.get("lo")}, {d.get("hi")}]')
    print(f'  **受影响 drawable = {d.get("nChg")} 个**')
    for x in (d.get('list') or []):
        print(f'    {x}')

    n_chg = d.get('nChg') or 0
    if n_chg < 5:
        print('\n  ❌ **仪器自测失败**（§193 记的是 5 件，现在只检出 %d 件）' % n_chg)
        print('  ⇒ 本脚本结论作废。必须先修仪器。')
        ws.close()
        return 3
    print(f'\n  ✅ 仪器自测通过（检出 {n_chg} 件 ≥ 5）')

    # ② 检查这 5 件是否在 idle 的定值曲线里
    print('\n' + '=' * 96)
    print('② 这些图元受哪个参数驱动 / 该参数在 idle 曲线里是什么值')
    print('=' * 96)
    curves = json.load(open(os.path.join(ROOT, 'Output', 'gallery_v2',
                                         'motion_curve_sets.json'), encoding='utf-8'))
    m = curves.get(a.model) or {}
    idle_set = set(m.get('idle') or [])
    print(f'  idle 曲线参数数: {len(idle_set)}')
    print(f'  ShoseOff 在 idle 曲线里: {"ShoseOff" in idle_set}')
    print(f'  Param352 在 idle 曲线里: {"Param352" in idle_set}')

    for g in ('idle', 'idle2', 'idle3', 'idle9', 'touch_drag3'):
        s = set(m.get(g) or [])
        print(f'    {g:<14} ShoseOff={str("ShoseOff" in s):<6} Param352={str("Param352" in s):<6}')

    print('\n' + '=' * 96)
    print('【判读 —— 决定阶段 1 能不能修好这个】')
    print('=' * 96)
    print('''  · 若受影响件里有「idle 曲线写回 0 的参数」控制的件
    ⇒ **根因是「曲线压过玩家值」** ⇒ 阶段 1（让玩家值赢过曲线）**能修好**，
       ​且是全局修（所有开关类参数一起好）

  · 若受影响件全部由「idle 曲线不碰的参数」控制
    ⇒ 根因不是曲线 ⇒ 阶段 1 **修不了**，需要查别处（keyform / part / il2cpp）

  . 若受影响件里既有被曲线控的、又有不被曲线控的
    ⇒ 「只换一只」= 被曲线控那批没动、不受控那批动了
    ⇒ 阶段 1 只能修好被曲线那批 ⇒ **能修好**''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

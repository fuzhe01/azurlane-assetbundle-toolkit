#!/usr/bin/env python3
"""验收「一只鞋」的核心机制：`_wdvSkipIdx` 是否真的让 `idle` 的 `ShoseOff` 恒 0 曲线失效。

## 真因（已确证，来自 §「idle 一只鞋」的实测注释 + 本轮复核）
```
Output/Live2D/ougen_8/motion/*.motion3.json 曲线计数：
  idle   582 条  含 ShoseOff=**True**（恒 0 定值曲线 [0,0,0,8,0]）
  idle9  109 条  含 ShoseOff=**False**
⇒ idle 下用户点 ShoseOff → 被 idle 曲线每帧覆写回 0 ⇒ 只切一只鞋
⇒ idle9 下没有该曲线 ⇒ 写入保住 ⇒ 两只都切
```
## 当时的修法（index.html:5547-5550）
```js
const ix=core.getParameterIndex(gid);
if(ix>=0) _wdvSkipIdx.add(ix);     // 加入 saveParameters 的跳过集
```
`_wdvSkipIdx` 的语义 = 「这些参数不参与保存 ⇒ 存档保留外部写入值 ⇒ loadParameters 复原成它」
⇒ 理论上能让 idle 曲线的 0 覆写失效。

## 本脚本要判死的
```
① `_wdvSkipIdx` 在点击后是否真的包含 ShoseOff 的索引
② 播放 idle 时 `ShoseOff` 的实际值是否保得住（不被覆写回 0）
③ 与 idle9 对比（那里本来就没曲线，应行为一致）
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
PREF = os.path.join(ROOT, '.diag', 'wdvshoe')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--param', default='ShoseOff')
    ap.add_argument('--port', type=int, default=10450)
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
                    return '__EXC:' + str(det.get('description') or '')[:200]
                return r.get('result', {}).get('value')
        return None

    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(3.5)

    print('=' * 92)
    print(f'验收「一只鞋」的核心机制（{a.model} / {a.param}）')
    print('=' * 92)

    JS_ST = """(()=>{
      try{
        const c=window.__l2CoreRef();
        const ix=c.getParameterIndex(%s);
        const v=(ix>=0)? +c.getParameterValueByIndex(ix).toFixed(4) : null;
        const pins=(window.__costumePinsByModel||{})[__MODEL__]||{};
        const pin=(pins[__PARAM__]!==undefined)? pins[__PARAM__] : null;
        const as=(window.__actionStatePinsByModel||{})[__MODEL__]||{};
        const aspin=(as[__PARAM__]!==undefined)? as[__PARAM__] : null;
        const mm=window.__l2ModelRef().internalModel.motionManager;
        const cur=String((mm.state||{}).currentGroup||'');
        /* _wdvSkipIdx 是否可达 */
        let skipHas=null, skipN=null;
        try{
          if(typeof window.__l2WdvSkipDbg==='function'){
            const d=window.__l2WdvSkipDbg();
            skipN=d.n; skipHas=d.has(%s);
          }
        }catch(e){}
        return JSON.stringify({v:v, pin:pin, aspin:aspin, cur:cur,
          skipN:skipN, skipHas:skipHas});
      }catch(e){ return 'ERR:'+e; }
    })()""".replace('__MODEL__', json.dumps(a.model)) \
              .replace('__PARAM__', json.dumps(a.param)) \
              % (json.dumps(a.param), json.dumps(a.param))

    def st(tag):
        r = ev(JS_ST, 30)
        print(f'  {tag:<24} {r}')
        try:
            return json.loads(r) if isinstance(r, str) else {}
        except Exception:
            return {}

    print('\n【⓪ 有没有 _wdvSkipIdx 的只读出口？】')
    print('  ' + str(ev("(()=>{ try{ return typeof window.__l2WdvSkipDbg; }catch(e){ return 'ERR'; } })()", 20)))

    for g in ('idle', 'idle9'):
        print(f'\n【播 {g}，点 {a.param} 开关，看值是否保得住】')
        ev("(()=>{ try{ window.__l2play(%s); }catch(e){} return 1; })()" % json.dumps(g), 25)
        time.sleep(2.2)
        st(f'{g} 基线')

        # 走产品入口：点 TouchDrag17（=ShoseOff 的判定区）
        clicked = ev("""(()=>{
          try{
            const rs=(window.__l2Rows? window.__l2Rows():[]);
            const row=rs.find(x=>x&&String(x.param)===%s);
            if(!row) return JSON.stringify({err:'no row'});
            const draw=String(row.draw||'');
            const p=window.__L2_SCREENOF(draw);
            if(!p||p.x===undefined) return JSON.stringify({err:'no screen pt', draw:draw});
            return JSON.stringify({ok:true, draw:draw, x:p.x, y:p.y});
          }catch(e){ return JSON.stringify({err:String(e)}); }
        })()""" % json.dumps(a.param), 60)
        print(f'  取点: {clicked}')
        d = {}
        try:
            d = json.loads(clicked) if isinstance(clicked, str) else {}
        except Exception:
            d = {}
        if not d.get('ok'):
            print('  ⊘ 取不到点 ⇒ 改用面板入口（只验证值是否保得住，不验点击路径）')
            ev("(()=>{ try{ window.__l2CostumeById(%s, 1); }catch(e){} return 1; })()"
               % json.dumps(a.param), 25)
        else:
            x, y = int(d['x']), int(d['y'])
            ev("(()=>{ const w=document.getElementById('l2wrap');"
               f"w.dispatchEvent(new PointerEvent('pointerdown',{{bubbles:true,cancelable:true,"
               f"clientX:{x},clientY:{y},button:0,buttons:1,pointerId:1,pointerType:'mouse',isPrimary:true}}));"
               f"w.dispatchEvent(new PointerEvent('pointerup',{{bubbles:true,cancelable:true,"
               f"clientX:{x},clientY:{y},button:0,buttons:0,pointerId:1,pointerType:'mouse',isPrimary:true}}));"
               "return 1; })()", 25)

        for tag, w in (('+0.3s', 0.3), ('+1.0s', 0.7), ('+2.5s', 1.5), ('+5.0s', 2.5)):
            time.sleep(w)
            st(f'{g} 点后 {tag}')

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    print('''  · 点后 pin 应为 1（用户意图），aspin 应为 null（不在 state_sets 里）
  · **idle 下 +2.5s / +5s 时 v 应仍 ≈1**（曲线被 skip 住 ⇒ 不被覆写回 0）
  · 若 idle 下 v 回到 0 而 idle9 下保住 1 ⇒ **_wdvSkipIdx 没生效**（缺陷仍在）
  · 若两者都保住 ⇒ 修法生效，用户报的现象需另找原因''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

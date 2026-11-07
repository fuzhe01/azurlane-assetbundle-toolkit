#!/usr/bin/env python3
"""验收 `save_parameter`/`id` 导出对前端的**实际**影响。

## 关键前提（本轮实测发现，必须写清）
```
那 5 行 `save_parameter == -1` **全部是 `kind='circle'`**
   10213433/34/35 → TouchDrag17/18/19
   10213447/48    → TouchIdle12/13
而「drag target 落盘」的判据只作用于 `kind='drag'` 的行
⇒ **两者不相交** ⇒ 那 5 行的保护在 `_saveDragTargets` 里**本来就不会被触发**
```
⇒ 本轮真正的收益有两条，不是「防止 5 行误存」：
```
① `id` 导出 ⇒ 存档键用真 id（不再退化成 param）⇒ **消除 8 组键碰撞**
② `save_parameter` 导出 ⇒ 判据 `!== -1` 从「恒真」变成「真的在判」（为 circle 路径铺路）
```

## 判据
```
① 落盘的键里出现**真 id**（10xxxxxx 形态），不再是 `param` 文本
② 同模型内 `touch_drag30/31/32` 三个 circle 行各自的 id 不同 ⇒ 键不再共用
③ `__l2Rows()` 能读到 `id`/`save_parameter`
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
PREF = os.path.join(ROOT, '.diag', 'idstr')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('verify_id_export'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='shengluyisi_5')
    ap.add_argument('--port', type=int, default=10246)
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
    print(f'验收 id / save_parameter 导出（{a.model}）')
    print('=' * 88)

    print('\n【① __l2Rows() 能读到新字段】')
    r = ev("""(()=>{
      try{
        const rs=window.__l2Rows? window.__l2Rows():[];
        const withId=rs.filter(x=>x&&x.id!==undefined&&x.id!==null);
        const withSp=rs.filter(x=>x&&x.save_parameter!==undefined);
        return JSON.stringify({total:rs.length, withId:withId.length, withSp:withSp.length,
          sampleId: withId.slice(0,3), sampleSp: withSp.slice(0,5)});
      }catch(e){ return JSON.stringify({err:''+e}); }
    })()""", 25)
    print(f'  {r}')

    print('\n【② 落盘键是否用真 id】')
    t = ev("""(()=>{
      try{
        const rs=(window.__l2Rows? window.__l2Rows():[]);
        const h=rs.find(r=>r&&r.revert===-1&&r.param&&r.kind==='drag'&&r.id!==undefined);
        if(!h) return 'no-row-with-id';
        const core=window.__l2ModelRef().internalModel.coreModel;
        const i=core.getParameterIndex(h.param);
        if(i>=0){ core.setParameterValueByIndex(i, (typeof h.start_value==='number'?h.start_value:0)+0.42); }
        window.__setItemCount=0;
        const ok=window.__l2SaveDragTargets? window.__l2SaveDragTargets(h) : 'no-fn';
        const keys=[]; for(let k=0;k<localStorage.length;k++){ const kk=localStorage.key(k);
          if(kk.indexOf('l2d_drag_')===0) keys.push([kk, localStorage.getItem(kk)]); }
        return JSON.stringify({ok, row:{id:h.id,param:h.param,kind:h.kind}, keys});
      }catch(e){ return 'ERR:'+e; }
    })()""", 30)
    print(f'  {t[:420]}')

    print('\n【③ 三个 circle 行的 id 是否各异（键不再共用的前提）】')
    r3 = ev("""(()=>{
      try{
        const rs=(window.__l2Rows? window.__l2Rows():[]);
        const sp=rs.filter(x=>x&&x.save_parameter===-1);
        return JSON.stringify(sp.map(x=>({id:x.id, param:x.param, draw:x.draw, kind:x.kind})));
      }catch(e){ return '[]'; }
    })()""", 25)
    print(f'  {r3[:420]}')

    print('\n' + '=' * 88)
    print('【判读】')
    print('=' * 88)
    print('''  · ① `withId` 应 == total；`withSp` 应有 5 条
  · ② 落盘键应是 `l2d_drag_<真id>_<sk>_<ship>_target`，**不是** `l2d_drag_<param>_...`
  · ③ 那 5 条 `save_parameter=-1` 全是 circle，id 各不同''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

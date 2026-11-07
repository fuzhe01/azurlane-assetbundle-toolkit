#!/usr/bin/env python3
"""量化「每帧无条件写」—— 用**页面已有出口**，不挂钩子。

## 上一版为什么失败
```
我替换 `paramExec.commit` 做观测 ⇒ 帧数 0~1、写入 0
⇒ 页面每帧调的是**内部引用**的 commit（闭包内捕获的原函数），
   替换 `pe.commit` 属性不影响内部调用路径
```
## 本版做法（纯读，不改行为）
```
① `paramExec.getLast()` / `__l2ExecDump()` —— 上一帧的裁决结果（cells 快照）
② `core.getParameterValueByIndex`  —— 当前实际值
③ 对每个 cell：`snap[k].val` 与当前值比较 ⇒ 差值=0 的就是「多余写」
④ 连采 N 帧，统计哪些参数**每帧都是多余写**（= 被钉死）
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
PREF = os.path.join(ROOT, '.diag', 'hgap2')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))

SAMPLE_JS = """(()=>{
  try{
    const pe=window.__l2ParamExecRef();
    const core=window.__l2CoreRef();
    if(!pe||!core) return JSON.stringify({err:'no refs'});
    const sn=pe.getLast()||{};
    const out={n:0, same:0, diff:0, rows:[]};
    for(const k in sn){
      const want=sn[k].val, prio=sn[k].prio;
      let cur=null;
      try{
        const ix=core.getParameterIndex(k);
        if(ix>=0) cur=+core.getParameterValueByIndex(ix).toFixed(6);
      }catch(e){}
      out.n++;
      const same=(cur!==null && Math.abs(want-cur)<1e-6);
      if(same) out.same++; else out.diff++;
      if(out.rows.length<200) out.rows.push({p:k, want:want, cur:cur, prio:prio, same:same});
    }
    return JSON.stringify(out);
  }catch(e){ return 'ERR:'+e; }
})()"""


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('diag_write_hgap2'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10442)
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
    print(f'量化「每帧无条件写」vs 真源「值达目标就不写」（{a.model}）')
    print('=' * 92)

    for tag, g in (('idle', 'idle'), ('touch_idle11', 'touch_idle11'), ('idle9', 'idle9')):
        print(f'\n【播 {tag}，连采 12 次】')
        ev("(()=>{ try{ window.__l2play(%s); }catch(e){} return 1; })()" % json.dumps(g), 25)
        time.sleep(0.6)
        agg = {}
        tot_n = tot_same = tot_diff = 0
        for i in range(12):
            r = ev(SAMPLE_JS, 30)
            try:
                d = json.loads(r) if isinstance(r, str) else {}
            except Exception:
                d = {}
            if not d or d.get('err'):
                continue
            tot_n += d.get('n') or 0
            tot_same += d.get('same') or 0
            tot_diff += d.get('diff') or 0
            for row in (d.get('rows') or []):
                p = row['p']
                e = agg.setdefault(p, {'n': 0, 'same': 0, 'prio': row.get('prio')})
                e['n'] += 1
                if row.get('same'):
                    e['same'] += 1
            time.sleep(0.12)

        # ⚠️ 2026-11-06（§306）**这个比例在加了守门之后会变 100%，那是假象**
        #   `getLast()` 读的是**意图**快照，不是「有没有真的写」
        #   ⇒ 守门跳过之后，快照值必然等于当前值 ⇒ 「多余写」比例自然变 100%
        #   ⇒ **真判据必须看 `__l2SkipRedundant`**（守门实际跳过了多少次写）
        skip_cnt = ev("(()=>{ try{ return +window.__l2SkipRedundant||0; }catch(e){ return -1; } })()", 20)
        print(f'  **__l2SkipRedundant = {skip_cnt}**（守门真正跳过的写次数）')
        pct = (tot_same / tot_n * 100) if tot_n else 0
        print(f'  累计裁决 {tot_n} 次：**多余写 {tot_same}（{pct:.1f}%）**，有效写 {tot_diff}')
        pinned = [(p, e) for p, e in agg.items() if e['n'] >= 8 and e['same'] == e['n']]
        print(f'  **每帧都被多余写（= 钉死）的参数: {len(pinned)} 个**')
        for p, e in sorted(pinned, key=lambda x: -x[1]['n'])[:15]:
            print(f'    {p:<18} 采样 {e["n"]} 次，全部多余（prio={e["prio"]}）')

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    print('''  · 真源 `if parameterValue ~= parameterTargetValue then` ⇒ **值已达目标就整段跳过**
  · 本页 `commit` 没有这个门 ⇒ 这些「多余写」每帧都在发生
  · 后果：`savedParameters` 被写成当前值 ⇒ `loadParameters()` 复原成它
          ⇒ motion 曲线在这一帧的贡献被**下一帧的反写抵消** ⇒ 曲线永远"推不动"
  · 「钉死」的参数 = 用户看到「动作里该动的件不动」的直接原因''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

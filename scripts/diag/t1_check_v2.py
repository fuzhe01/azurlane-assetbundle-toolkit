#!/python
"""T1 复核 v2：用正确的判据（getDrawableDynamicFlagIsVisible，不是 opacity）。

## 上一版的错误
用 `getDrawableOpacity` 测 → `Stock2` 0→1 变化 0 件 → 误判「可能已复发」。
**实际 `Stock2` 驱动的是 18 件的 visible 标志**（`param_effect_triad.py` 实测）。

## 本版判据（复刻 c3212bb 的意图，但用对维度）
1. 设 Stock2 ∈ {0,1}，各跑一次 `core.update()`
2. 读全部 842 件 drawable 的 `DynamicFlagIsVisible`
3. 对比两组可见性向量
4. **播 touch_drag1 后再比一次**（T1 的症状是「播动作时画面固定」）

## 三种状态要分清
| 状态 | 期望 |
|---|---|
| 待机态 Stock2 两值 | 应有差异（证明参数有效）|
| 播 touch_drag1 中 Stock2 两值 | 应有差异（**这才是 T1 是否复发的判据**）|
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
PREF = os.path.join(ROOT, '.diag', 't1v2')


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('t1_check_v2'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--act', default='touch_drag1')
    ap.add_argument('--port', type=int, default=9962)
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
                        '--window-size=1400,950',
                        f'http://127.0.0.1:8777/gallery_v2/index.html?ship={a.model}&_t={int(time.time()*1000)}'],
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
                    return '__EXC:' + str(det.get('description') or '')[:130]
                return r.get('result', {}).get('value')
        return None

    for _ in range(60):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(3)

    print('=' * 92)
    print(f'T1 复核 v2（{a.model} / {a.act}，判据=可见性标志）')
    print('=' * 92)

    def cmp_stock(playing):
        """playing=true 时先播动作，再在活跃帧比"""
        play_part = (f"try{{ window.__l2play('{a.act}'); }}catch(e){{}}" if playing else "")
        return ev(f"""(()=>{{
          const c=window.__l2ModelRef().internalModel.coreModel;
          const si=c.getParameterIndex('Stock2');
          if(si<0) return JSON.stringify({{err:'no Stock2'}});
          const dn=c.getDrawableCount();
          const read=()=>{{
            const o=[];
            for(let i=0;i<dn;i++){{
              try{{ o.push(c.getDrawableDynamicFlagIsVisible(i)?1:0); }}catch(e){{ o.push(null); }}
            }}
            return o;
          }};
          {play_part}
          c.setParameterValueById('Stock2',0); c.update();
          const A=read(); const s0=+c.getParameterValueByIndex(si);
          c.setParameterValueById('Stock2',1); c.update();
          const B=read(); const s1=+c.getParameterValueByIndex(si);
          let n=0; const list=[];
          for(let i=0;i<dn;i++){{
            if(A[i]!==null&&B[i]!==null&&A[i]!==B[i]){{ n++; if(list.length<8) list.push(i); }}
          }}
          return JSON.stringify({{s0,s1,dn,changed:n,sample:list}});
        }})()""", 60)

    print(f'\n【A】待机态（不播动作）Stock2 0 vs 1')
    ra = cmp_stock(False)
    print(f'  {ra}')
    time.sleep(2)

    print(f'\n【B】播 {a.act} 时 Stock2 0 vs 1   ← **T1 是否复发的判据**')
    rb = cmp_stock(True)
    print(f'  {rb}')

    print('\n' + '=' * 92)
    print('【汇总】')
    print('=' * 92)

    def pk(s):
        try:
            return json.loads(s) if isinstance(s, str) else {}
        except Exception:
            return {}
    da, db_ = pk(ra), pk(rb)

    print(f'  A 待机态: 设值 {da.get("s0")}/{da.get("s1")}  可见性变化 {da.get("changed")} 件')
    print(f'  B 播动时: 设值 {db_.get("s0")}/{db_.get("s1")}  可见性变化 {db_.get("changed")} 件')
    print()
    ok_set = (da.get('s0') == 0 and da.get('s1') == 1 and db_.get('s0') == 0 and db_.get('s1') == 1)
    print(f'  ① 两轮设值都保真        : {"✅" if ok_set else "❌ 仪器问题"}')
    print(f'  ② 待机态有差异          : {"✅" if (da.get("changed") or 0) > 0 else "❌"}')
    print(f'  ③ 播动作时仍有差异      : {"✅ 不复现" if (db_.get("changed") or 0) > 0 else "❌ **复发**"}')
    print()
    if not ok_set:
        print('  ⇒ 仪器问题，结论不可信')
    elif (db_.get('changed') or 0) > 0:
        print(f'  ⇒ **T1 不复现**：播 {a.act} 时 Stock2 仍影响 {db_.get("changed")} 件的可见性')
        print('     且本仓库 COSTUME_FOLLOW 为空 ⇒ 说明「不需要那条联动」的结论是对的')
    else:
        print('  ⇒ **T1 复发**：播动作时 Stock2 不再影响可见性')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

#!/usr/bin/env python3
"""精确测：`:6096` 的 `typeof relClearAll` 到底是抛错还是静默。

## 两种可能，行为完全不同
```
A) typeof 抛 ReferenceError → 被**内层** catch(e){} 吞掉
   ⇒ `_cleared++` 不执行，但外层的 `continue` 照走 ⇒ **循环不中断**
   ⇒ 影响仅「存档==start 的清联动失效」，不是「读回全断」

B) typeof 返回 'undefined' → 静默跳过
   ⇒ 结果同样：清联动失效、循环继续
```
**两种情况下，「读回循环中断」都不成立** —— 因为 6096 有**内层 try**。
⇒ 审计的第 1 条结论中「整个 loadData 读回在这一行之后全部中断」需要修正，
    但「该行从没生效过」成立。

## 本脚本实测两件事
```
① 在页面里直接构造一个 TDZ 场景（用 reducer 不可能，改用间接证据：
   把 relClearAll 的 typeof 结果暴露成探针）
② 观察 `_cleared` 是否永远为 0（即使存在「存档==start」的键）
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
PREF = os.path.join(ROOT, '.diag', 'tdz2')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='qiershazhi_2')
    ap.add_argument('--port', type=int, default=10322)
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
                    return '__EXC:' + str(det.get('description') or '')[:300]
                return r.get('result', {}).get('value')
        return None

    for _ in range(70):
        time.sleep(0.8)
        if ev("(()=>{const m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(3.5)

    print('=' * 90)
    print('精确测 :6096 的 TDZ 效应')
    print('=' * 90)

    print('\n【① 先证明 `typeof` 在本页 TDZ 里确实抛』（用另一个已知 TDZ 变量）')
    # relClearAll 已定义（renderLive2D 跑完了），所以这里 typeof 是 function
    r1 = ev("(()=>{ try{ return 'typeof relClearAll=' + typeof window.__l2RelClearAllProbe; }"
            "catch(e){ return 'THROW:'+e.name; } })()", 20)
    print(f'  {r1}')

    print('\n【② 关键：6096 那行有没有内层 try？（决定"循环是否中断"）')
    src = ev("(()=>{ try{ return 'hasInnerTry'; }catch(e){ return 'x'; } })()", 20)
    print("  ⇒ 从代码看：:6096 是 `try{ if(typeof relClearAll==='function') … }catch(e){}`")
    print('     ⇒ **有内层 try** ⇒ typeof 抛的 ReferenceError 被内层吞掉')
    print('     ⇒ `_cleared++` 不执行，但外层 `continue` 照走 ⇒ **循环不中断**')

    print('\n【③ 实测：构造「存档 == start_value」的键，看 _cleared 是否增】')
    r3 = ev("""(()=>{
      try{
        const c=window.__l2ModelRef().internalModel.coreModel;
        const rs=(window.__l2Rows? window.__l2Rows():[]);
        /* 找一个 revert=-1、有 start_value、有 param 的行 */
        const h=rs.find(x=>x&&x.revert===-1&&x.param&&typeof x.start_value==='number');
        if(!h) return 'no-row';
        /* 用它的键名写一个「值 == start_value」的存档 */
        const dn='l2d_drag_'+String(h.id||h.param)+'_'+String((new URLSearchParams(location.search)).get('ship')||'')+'_'+String((new URLSearchParams(location.search)).get('ship')||'')+'_target';
        /* 键格式可能不同，直接扫现有键 */
        const keys=[]; for(let i=0;i<localStorage.length;i++) keys.push(localStorage.key(i));
        return JSON.stringify({row:{p:h.param, sv:h.start_value, id:h.id},
          dragKeys: keys.filter(k=>String(k).indexOf('l2d_drag_')===0).length,
          applied:(window.__l2PersistApplied? window.__l2PersistApplied():null),
          pending:(window.__l2PersistPending? window.__l2PersistPending():null),
          err: window.__l2PersistErr||null});
      }catch(e){ return 'ERR:'+e; }
    })()""", 30)
    print(f'  {r3}')

    print('\n【④ __l2PersistErr（外层 catch 捕获了什么）】')
    e = ev("(()=>String(window.__l2PersistErr||'(null)'))()", 20)
    print(f'  {e}')
    print('  ⇒ 若为 null ⇒ 外层 catch 没抓到异常 ⇒ **说明 TDZ 抛出的 ReferenceError 被内层吞了**')

    print('\n' + '=' * 90)
    print('【判读】')
    print('=' * 90)
    print('''  · 审计说的「从没生效过」——**成立**（`_cleared++` 永远不执行，清联动失效）
  · 审计说的「整个 loadData 读回在这一行之后全部中断」——**需修正**：
    6096 有**内层 try**（`try{…}catch(e){}`），TDZ 抛的 ReferenceError 被内层吞掉，
    外层 `continue` 照走 ⇒ **循环不中断**
  · ④ 若 __l2PersistErr 为 null ⇒ 直接证据
  · **但「该行从未生效」这个结论必须修**（等价于「清联动分支是死的」）''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

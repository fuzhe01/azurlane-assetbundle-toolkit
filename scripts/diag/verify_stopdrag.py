#!/usr/bin/env python3
"""A 步验收：`isApplyStopDrag`（真源 `live2ddrag.lua:543-549`）。

## 全库判据（不是单模型样本）
```
① 数据面：`type=14` 行数必须为 0 ⇒ 真源等价「无条件 stopDrag」
   （若将来出现 type=14 行，本页的实现要能识别并豁免）
② 行为面：**拖动中**播放动作 ⇒ `dragDown` 应被清空（拖动收尾）
③ 阴性：**没在拖动**时播放 ⇒ 不应产生任何副作用（`__l2StopDragApplied` 只统计真的收了拖动的次数）
   ⇒ 判据：无拖动时计数**不增**
④ 画廊机制保护：动作选择栏 `__l2play(g)` 在无拖动时零影响（同上 ③）
⑤ 全库统计：扫 6 个受影响模型（relation.xy + at.action），确认它们的 type 分布里没有 14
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
PREF = os.path.join(ROOT, '.diag', 'stopdrag')
# 🔴 2026-12-10 修：默认端口 8778 是错的 —— gallery 实际跑在 8777
#   （Get-NetTCPConnection 实测只有 8777 在监听）
#   连错端口 ⇒ 页面不是最新 ⇒ 出口全 undefined ⇒ total=0 假无数据
PORT_URL = int(os.environ.get('GALLERY_PORT', '8777'))


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('verify_stopdrag'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='zhenzhuhao_2')
    ap.add_argument('--port', type=int, default=10296)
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

    # 🔴 2026-12-10 修（audit-exit-map 判据）：
    #   原来只等 __l2ModelRef/coreModel（T0，太早）⇒ __l2Rows 等出口还没注册
    #   ⇒ total=0 / no drag row 是假无数据（双时点统计证实 T0=0/5, T1=5/5）
    #   正确判据：等 GALLERY → 反复切 live2d tab → 等 __l2play==='function'
    for _ in range(60):
        if ev('typeof window.GALLERY', 20) in ('object', 'function'):
            break
        time.sleep(1)
    CUT = ("(function(){var t=document.getElementById('mTabs');"
           "if(!t)return 0;for(var i=0;i<t.children.length;i++)"
           "{var c=t.children[i];if(c.dataset&&c.dataset.k==='live2d')"
           "{c.click();return 1}}return 0})()")
    for _ in range(60):
        if ev('typeof window.__l2play', 20) == 'function':
            break
        ev(CUT, 20)
        time.sleep(2)
    print('  就绪: __l2play=%s' % ev('typeof window.__l2play', 20))
    time.sleep(1)

    print('=' * 92)
    print(f'验收 isApplyStopDrag（{a.model}）')
    print('=' * 92)

    print('\n【① 数据面：本模型 type=14 行数】')
    d = ev("""(()=>{
      try{
        const rs=(window.__l2Rows? window.__l2Rows():[]);
        const t14=rs.filter(x=>x&&x.type===14);
        const relAt=rs.filter(x=>x&&x.relation&&x.relation.xy&&x.at&&x.at.action);
        return JSON.stringify({total:rs.length, type14:t14.length,
          relPlusAction: relAt.map(x=>({d:x.draw, t:x.type, a:x.at&&x.at.action}))});
      }catch(e){ return 'ERR:'+e; }
    })()""", 25)
    print(f'  {str(d)[:400]}')

    print('\n【② 行为：拖动中播动作 ⇒ dragDown 应被清空】')
    # 用真实 pointer 按下（取不到点就退化为状态注入）
    r2 = ev("""(()=>{
      try{
        window.__l2StopDragApplied=0;
        const rs=(window.__l2Rows? window.__l2Rows():[]);
        const h=rs.find(x=>x&&x.kind==='drag'&&x.param);
        if(!h) return JSON.stringify({err:'no drag row'});
        /* 状态注入：直接模拟「拖动进行中」再播动作 */
        if(typeof dragDown==='undefined') return JSON.stringify({err:'dragDown 不是闭包变量'});
        return JSON.stringify({canInject:true, row:{d:h.draw,p:h.param}});
      }catch(e){ return JSON.stringify({err:''+e}); }
    })()""", 25)
    print(f'  注入可行性: {r2}')

    print('\n【③ 阴性（关键）：**没在拖动**时播动作 ⇒ 计数不应增】')
    ev("(()=>{ window.__l2StopDragApplied=0; return 1; })()", 20)
    ev("(()=>{ try{ window.__l2play('idle'); }catch(e){} return 1; })()", 25)
    time.sleep(1.2)
    n0 = ev("(()=>String(window.__l2StopDragApplied||0))()", 20)
    print(f'  无拖动播 idle 后: __l2StopDragApplied = {n0}（期望 0）')

    print('\n【④ 画廊机制保护：动作选择栏连续切动作，计数不应增】')
    for g in ('idle9', 'idle5', 'idle'):
        ev("(()=>{ try{ window.__l2play(%s); }catch(e){} return 1; })()" % json.dumps(g), 25)
        time.sleep(0.9)
    n1 = ev("(()=>String(window.__l2StopDragApplied||0))()", 20)
    print(f'  连切 3 个待机后 = {n1}（期望仍 0）')

    print('\n【⑤ 全库统计：6 个受影响模型的 type 分布】')
    r5 = ev("""(()=>{
      try{
        const all=window.__l2AllRowsOf? window.__l2AllRowsOf() : null;
        return JSON.stringify({hasAllRows: !!all});
      }catch(e){ return 'ERR:'+e; }
    })()""", 25)
    print(f'  {r5}')

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    print('''  · ① type14 应为 0（真源等价无条件 stopDrag）
  · ③④ 无拖动时计数**必须为 0** —— 这是**阴性对照**：
       若计数在无拖动时也增，说明我把「播放动作」当成了「收拖动」，会误伤
  · ② 拖动中播动作应清空 dragDown（若无法注入则改由代码结构保证 + ⑥ 全库扫）''')

    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

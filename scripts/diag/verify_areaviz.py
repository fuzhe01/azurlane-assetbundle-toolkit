#!/usr/bin/env python3
"""验收 `drawAreas()` 缺陷修复：打开判定区开关不得抛异常。

## 为什么这个判据以前是「伪绿」（审计抓出）
```
WF-16 第 3 步比的是 `shapes[0].length === usable.length` + `labels === __L2_HITSHOW`
而 `drawPolygon` 循环在抛错**之前**已经填了一半 ⇒ 数组长度对得上
`labels` 又走 `__L2_HITSHOW`（那个函数在错误点**之后**才定义，没坏）
⇒ 两边都对，但中间抛了 ReferenceError。**判据落在错误点两侧，绕开了它。**
```

## 本判据（必须落在「错误会在哪冒出来」）
```
① 装 `window.onerror` 收集器
② 点 #l2AreasBtn 两次（开→关），再开一次
③ 停 1.5s（ticker 每帧都调 drawAreas）
④ **判据：错误收集器必须为空**
⑤ 阴性（有区分力）：故意调一个必定抛错的函数，确认收集器能捕获
   ⇒ 证明 ① 真的在工作，不是恒空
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
PREF = os.path.join(ROOT, '.diag', 'areaviz')
PORT_URL = int(os.environ.get('GALLERY_PORT', '8778'))


def main():
    # S514 资源闸门：多 Chrome 并发会打满内存/CPU（实测每个 160~300MB + 单核 100%%）
    try:
        import probe_guard
    except Exception:
        probe_guard = None
    if probe_guard and not probe_guard.acquire('verify_areaviz'):
        print('[SKIP] 已有探针在跑 ⇒ 本探针退出（避免 Chrome 叠加）')
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--port', type=int, default=10470)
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

    def ev(expr, t=120):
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

    a_ = Assert(f'drawAreas {a.model}')
    print('=' * 92)
    print('验收 drawAreas 缺陷修复（判定区开关不得抛异常）')
    print('=' * 92)

    # ① 装错误收集器
    print('\n【① 装 window.onerror 收集器】')
    ev("""(()=>{
      try{
        window.__areaErrs=[];
        window.onerror=function(msg,src,line,col,err){
          try{ window.__areaErrs.push(String(msg)+' @'+String(line)+':'+String(col)); }catch(e){}
          return false;
        };
        return 'ok';
      }catch(e){ return 'ERR:'+e; }
    })()""", 25)
    print(f'  {ev("(()=>{ try{ return typeof window.onerror; }catch(e){ return \"ERR\"; } })()", 20)}')

    # ⑤ 阴性优先：先证明收集器能捕获
    print('\n【⑤ 阴性（先做）：证明收集器真的在工作】')
    # ⚠️ 上一版写的是 `try{ window.__undefinedFnZzz(); }catch(e){}` ——
    #    **被自己 catch 掉了** ⇒ window.onerror 收不到 ⇒ 阴性恒 0
    #    ⇒ 那个「正测通过」没有区分力（假绿，正是本项目 §303/§306 反复踩的形态）。
    #    改成**不 catch**：真正未捕获的 ReferenceError 才会触发 window.onerror；
    #    同时 CDP 的 Runtime.evaluate 会把它包进 exceptionDetails ⇒ 返回 `__EXC:`
    #    ⇒ 两条通路任一命中即证明「观测装置有效」。
    rn = ev("(()=>{ window.__undefinedFnZzz(); })()", 20)
    print(f'  故意抛错的返回值: {str(rn)[:120]}')
    time.sleep(0.4)
    errs0 = ev("(()=>{ try{ return JSON.stringify(window.__areaErrs||[]); }catch(e){ return 'ERR'; } })()", 20)
    print(f'  故意抛错后收集到: {errs0}')
    ne0 = len(json.loads(errs0)) if isinstance(errs0, str) and errs0.startswith('[') else 0
    a_.check('阴性：故意抛的错必须被观测到（返回值含 __EXC 或 onerror 收到）',
             {'n': ne0, 'ret': str(rn)[:60]}, ok=(ne0 >= 1 or '__EXC' in str(rn)))

    # 清空，再做正测
    ev("(()=>{ try{ window.__areaErrs=[]; }catch(e){} return 1; })()", 20)

    # ③ 点判定区开关
    print('\n【③ 点 #l2AreasBtn 三次（开→关→开），停 1.5s 让 ticker 跑】')
    for i in range(3):
        r = ev("(()=>{ try{ const b=document.getElementById('l2AreasBtn');"
               "if(!b) return 'no-btn'; b.click(); return 'clicked'; }catch(e){ return 'ERR:'+e; } })()", 25)
        print(f'  第 {i+1} 次: {r}')
        time.sleep(0.5)
    time.sleep(1.5)

    errs = ev("(()=>{ try{ return JSON.stringify(window.__areaErrs||[]); }catch(e){ return 'ERR'; } })()", 20)
    print(f'  收集到的错误: {errs}')
    try:
        el = json.loads(errs) if isinstance(errs, str) else []
    except Exception:
        el = []
    a_.check('正测：打开判定区开关**不得**抛任何错误',
             {'errors': el[:5], 'n': len(el)}, ok=(len(el) == 0))

    # ④ 顺带：几何与标签数量应自洽
    print('\n【④ 顺带核对：__L2_HITSHOW 与 areaViz 状态】')
    r4 = ev("(()=>{ try{ const h=window.__L2_HITSHOW? window.__L2_HITSHOW() : null;"
            "return JSON.stringify({n: h? h.length : null}); }catch(e){ return 'ERR'; } })()", 25)
    print(f'  {r4}')
    a_.check('__L2_HITSHOW 必须可调用且返回数组',
             r4, ok=('"n"' in str(r4) and 'null' not in str(r4)))

    a_.finish()
    ws.close()
    subprocess.run(['powershell.exe', '-NoProfile', '-Command', kill],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == '__main__':
    sys.exit(main())

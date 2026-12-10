"""直接测 cycle：不走 L2PALETTE，只用 __l2PaletteState + __l2PaletteCycle。"""
import io
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit\scripts\diag')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import websocket
import chrome_tree

EDGE = r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
BASE = 'http://127.0.0.1:8777/gallery_v2/index.html'

PROBE = r"""
(function(){
  var o = {steps: []};
  function S(k, v){ o.steps.push(k + ' = ' + JSON.stringify(v)); }
  try{
    var st = (typeof window.__l2PaletteState === 'function') ? window.__l2PaletteState() : null;
    S('state', st);
    if(!st || !st.axisIds || !st.axisIds.length){ S('无轴', true); return JSON.stringify(o); }

    var m = window.__l2ApplyModel || (window.__l2ModelRef && window.__l2ModelRef());
    var c = m && m.internalModel && m.internalModel.coreModel;
    S('core 可见', !!c);
    if(!c) return JSON.stringify(o);

    var ax = st.axisIds[0];
    var pi = c.getParameterIndex(ax);
    var n = c.getParameterCount();
    S('axis', ax);
    S('pi', pi);
    S('n', n);
    S('piValid', pi >= 0 && pi < n);
    S('v0', c.getParameterValueByIndex(pi));
    S('min/max', [c.getParameterMinimumValue(pi), c.getParameterMaximumValue(pi)]);

    /* ① 记录调用前的诊断变量 */
    S('before cycleErr', window.__l2PaletteCycleErr || null);

    /* ② 调 cycle */
    var ret = (typeof window.__l2PaletteCycle === 'function')
              ? window.__l2PaletteCycle(ax) : 'no-exit';
    S('cycle 返回', ret);

    /* ③ 调用后的诊断变量 */
    S('after cycleErr', window.__l2PaletteCycleErr || null);
    S('after cycleOk', window.__l2PaletteCycleOk || null);

    /* ④ core 实际值 */
    S('v1', c.getParameterValueByIndex(pi));

    /* ⑤ 再调一次看是否循环到 min */
    var ret2 = (typeof window.__l2PaletteCycle === 'function')
               ? window.__l2PaletteCycle(ax) : 'no-exit';
    S('cycle2 返回', ret2);
    S('v2', c.getParameterValueByIndex(pi));
    S('after cycleOk2', window.__l2PaletteCycleOk || null);

    /* ⑥ HUD 侧 values */
    var st2 = window.__l2PaletteState();
    S('state2.values', st2 ? st2.values : null);
  }catch(e){ S('EXCEPTION', String(e && e.stack || e).slice(0,300)); }
  return JSON.stringify(o);
})()
"""

port = 20400
prof = os.path.join(os.environ.get('TEMP', '.'), 'edge_cy_%d' % port)
os.makedirs(prof, exist_ok=True)
url = '%s?ship=wuzang_3&_t=%d' % (BASE, int(time.time()))

proc = chrome_tree.launch(
    [EDGE, '--headless=new', '--remote-debugging-port=%d' % port,
     '--remote-allow-origins=*', '--user-data-dir=' + prof,
     '--no-first-run', '--no-default-browser-check',
     '--noerrdialogs', '--do-not-de-elevate',
     '--disable-background-timer-throttling',
     '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
     '--window-size=1400,900', url],
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

try:
    for _ in range(40):
        time.sleep(1)
        try:
            with urllib.request.urlopen('http://127.0.0.1:%d/json/list' % port, timeout=3) as r:
                lst = json.loads(r.read().decode('utf-8'))
            if [x for x in lst if 'gallery_v2' in str(x.get('url', ''))]:
                break
        except Exception:
            pass
    time.sleep(15)
    with urllib.request.urlopen('http://127.0.0.1:%d/json/list' % port, timeout=3) as r:
        lst = json.loads(r.read().decode('utf-8'))
    gp = [x for x in lst if 'gallery_v2' in str(x.get('url', ''))
          and x.get('webSocketDebuggerUrl')]
    ws = websocket.create_connection(gp[0]['webSocketDebuggerUrl'], timeout=25, max_size=None)
    try:
        mid = [10]

        def ev(expr):
            mid[0] += 1
            ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                                'params': {'expression': expr, 'returnByValue': True}}))
            while True:
                m2 = json.loads(ws.recv())
                if m2.get('id') == mid[0]:
                    r2 = m2.get('result', {})
                    if r2.get('exceptionDetails'):
                        return 'EXC'
                    return r2.get('result', {}).get('value')

        ev("(function(){var t=document.getElementById('mTabs');"
           "for(var i=0;i<t.children.length;i++){var c=t.children[i];"
           "if(c.dataset&&c.dataset.k==='live2d'){c.click();return 1}}return 0})()")

        for k in range(40):
            time.sleep(2)
            mv = ev('String(window.__l2PaletteMountedFor||"")')
            if mv:
                print('  就绪 @%ds mountedFor=%s' % ((k + 1) * 2, mv))
                break

        v = ev(PROBE)
    finally:
        try:
            ws.close()
        except Exception:
            pass

    print()
    print('=== wuzang_3 cycle 实测 ===')
    try:
        d = json.loads(v)
    except Exception:
        print('  解析失败:', str(v)[:300])
        sys.exit(1)
    for s in d.get('steps') or []:
        print('  ', s)
finally:
    try:
        subprocess.run(['cmd', '/c', 'taskkill', '/F', '/T', '/PID', str(proc.pid)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20)
    except Exception:
        pass
    try:
        if proc.poll() is None:
            proc.kill()
    except Exception:
        pass
    try:
        ps = ("Get-CimInstance Win32_Process -Filter \"Name='msedge.exe'\" | "
              "Where-Object { $_.CommandLine -like '*%s*' } | "
              "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
              % prof.replace('\\', '\\\\'))
        subprocess.run(['powershell.exe', '-NoProfile', '-Command', ps],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=25)
    except Exception:
        pass
    shutil.rmtree(prof, ignore_errors=True)
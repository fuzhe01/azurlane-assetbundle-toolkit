"""验证分屏线修复：读 splitScreenX 的真实返回值，判断是否落在画布内。

## 判据（DoD 6.5：读载荷，不读状态标签）
```
✅ 通过：0 <= sx <= canvasWidth，且不同 param 值给出不同 sx（单调）
❌ 失败：sx > canvasWidth（线在画布外，band 永远命中不了）
```
"""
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
  var o = {pts: []};
  try{
    var m = window.__l2ModelRef && window.__l2ModelRef();
    if(!m) return JSON.stringify({err:'no-model'});
    var im = m.internalModel, core = im && im.coreModel;
    var cv = document.querySelector('canvas');
    var r = cv ? cv.getBoundingClientRect() : null;
    o.canvas = r ? {left:+r.left.toFixed(1), w:+r.width.toFixed(1), h:+r.height.toFixed(1)} : null;

    /* 读 splitScreenX 的真实返回值：扫描 Param373 的 0..20 */
    if(typeof window.__l2SplitDbg !== 'function') return JSON.stringify({err:'no-splitdbg'});

    var pi = core.getParameterIndex('Param373');
    o.pi = pi;
    o.piValid = (pi >= 0 && pi < core.getParameterCount());
    if(!o.piValid) return JSON.stringify(o);

    var orig = core.getParameterValueByIndex(pi);
    o.origVal = orig;

    for(var v = 0; v <= 20; v += 5){
      try{ core.setParameterValueByIndex(pi, v); }catch(e){}
      var dbg = window.__l2SplitDbg(300);
      var row = null;
      for(var k = 0; k < (dbg||[]).length; k++){
        if(dbg[k] && dbg[k].id === 'Param373') row = dbg[k];
      }
      o.pts.push({
        val: v,
        sx: row ? (typeof row.sx === 'number' ? +row.sx.toFixed(2) : row.sx) : null,
        sxErr: row ? row.sxErr : 'no-row'
      });
    }
    try{ core.setParameterValueByIndex(pi, orig); }catch(e){}
    o.restored = core.getParameterValueByIndex(pi);
  }catch(e){ o.err = String(e && e.stack || e).slice(0,300); }
  return JSON.stringify(o);
})()
"""

port = 21000
prof = os.path.join(os.environ.get('TEMP', '.'), 'edge_sp2_%d' % port)
os.makedirs(prof, exist_ok=True)
url = '%s?ship=ougen_8&_t=%d' % (BASE, int(time.time()))

proc = chrome_tree.launch(
    [EDGE, '--headless=new', '--remote-debugging-port=%d' % port,
     '--remote-allow-origins=*', '--user-data-dir=' + prof,
     '--no-first-run', '--no-default-browser-check',
     '--noerrdialogs', '--do-not-de-elevate',
     '--disable-background-timer-throttling',
     '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
     '--window-size=1600,1000', url],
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
    time.sleep(10)
    with urllib.request.urlopen('http://127.0.0.1:%d/json/list' % port, timeout=3) as r:
        lst = json.loads(r.read().decode('utf-8'))
    gp = [x for x in lst if 'gallery_v2' in str(x.get('url', ''))
          and x.get('webSocketDebuggerUrl')]
    ws = websocket.create_connection(gp[0]['webSocketDebuggerUrl'], timeout=25, max_size=None)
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
                    return 'EXC:' + str(r2['exceptionDetails'])[:150]
                return r2.get('result', {}).get('value')

    try:
        ev("(function(){var t=document.getElementById('mTabs');"
           "for(var i=0;i<t.children.length;i++){var c=t.children[i];"
           "if(c.dataset&&c.dataset.k==='live2d'){c.click();return 1}}return 0})()")
        for k in range(40):
            time.sleep(2)
            if ev('String(!!(window.__l2ModelRef&&window.__l2ModelRef()))') == 'true':
                print('  模型就绪 @%ds' % ((k + 1) * 2))
                break
        time.sleep(4)
        v = ev(PROBE)
    finally:
        try:
            ws.close()
        except Exception:
            pass

    print()
    print('=== splitScreenX 真实返回值（ougen_8）===')
    try:
        d = json.loads(v)
    except Exception:
        print('  解析失败:', str(v)[:300])
        sys.exit(1)

    if d.get('err'):
        print('  ❌', d['err'])
        sys.exit(1)

    cw = (d.get('canvas') or {}).get('w')
    print('  画布宽: %s' % cw)
    print('  pi=%s valid=%s origVal=%s restored=%s'
          % (d.get('pi'), d.get('piValid'), d.get('origVal'), d.get('restored')))
    print()
    print('  %-6s %-12s %-10s %s' % ('val', 'sx', '在画布内?', '备注'))
    ok = True
    for p in d.get('pts') or []:
        sx = p.get('sx')
        if sx is None:
            inside = '❌ null'
            ok = False
        elif isinstance(sx, (int, float)):
            inside = '✅' if (0 <= sx <= (cw or 1e9)) else '❌ 画布外'
            if not (0 <= sx <= (cw or 1e9)):
                ok = False
        else:
            inside = '?'
            ok = False
        print('  %-6s %-12s %-10s %s' % (p.get('val'), sx, inside, p.get('sxErr') or ''))

    # 单调性：不同 val 应给不同 sx
    sxs = [p.get('sx') for p in (d.get('pts') or [])
           if isinstance(p.get('sx'), (int, float))]
    mono = len(set(sxs)) == len(sxs) and len(sxs) >= 2
    print()
    print('  单调性（不同 val 给不同 sx）:', '✅' if mono else '❌')

    print()
    print('=' * 60)
    verdict = 'PASS' if (ok and mono) else 'FAIL'
    print('VERDICT: %s' % verdict)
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
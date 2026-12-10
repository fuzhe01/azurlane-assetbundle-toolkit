"""判定 __l2PaletteCycle 实际生效的是哪一版。"""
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
  var o = {};
  try{
    var f = window.__l2PaletteCycle;
    o.typeof = typeof f;
    o.source = f ? String(f).slice(0, 400) : null;
    o.len = f ? String(f).length : 0;

    /* 判断依据：本体版里有 'axes.find'，包装版里有 'return true' */
    var src = String(f || '');
    o.isWrapper = src.indexOf('return true') >= 0 && src.indexOf('axes.find') < 0;
    o.isBody = src.indexOf('axes.find') >= 0;
    o.hasMyDiag = src.indexOf('__l2PaletteCycleErr') >= 0;

    /* 同时看 Reset / Mount 的来源 */
    o.resetSrc = String(window.__l2PaletteReset || '').slice(0, 150);
    o.mountSrc = String(window.__l2PaletteMount || '').slice(0, 150);

    /* Ambient API 是否挂上 */
    o.hasAmbientApi = !!window.L2DAmbient;
    o.apiKeys = window.L2DAmbient ? Object.keys(window.L2DAmbient) : null;
  }catch(e){ o.err = String(e).slice(0,200); }
  return JSON.stringify(o);
})()
"""

port = 20500
prof = os.path.join(os.environ.get('TEMP', '.'), 'edge_ver_%d' % port)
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

    try:
        ev("(function(){var t=document.getElementById('mTabs');"
           "for(var i=0;i<t.children.length;i++){var c=t.children[i];"
           "if(c.dataset&&c.dataset.k==='live2d'){c.click();return 1}}return 0})()")
        for k in range(40):
            time.sleep(2)
            if ev('String(window.__l2PaletteMountedFor||"")'):
                print('  就绪 @%ds' % ((k + 1) * 2))
                break
        v = ev(PROBE)
    finally:
        try:
            ws.close()
        except Exception:
            pass

    print()
    print('=== __l2PaletteCycle 版本判定 ===')
    try:
        d = json.loads(v)
    except Exception:
        print('  解析失败:', str(v)[:300])
        sys.exit(1)
    for k in ['typeof', 'len', 'isWrapper', 'isBody', 'hasMyDiag',
              'hasAmbientApi', 'apiKeys', 'err']:
        if k in d:
            print('  %-16s %r' % (k, d[k]))
    print()
    print('  source[:400]:')
    print('   ', str(d.get('source'))[:400])
    print()
    print('  mountSrc:', str(d.get('mountSrc'))[:150])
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
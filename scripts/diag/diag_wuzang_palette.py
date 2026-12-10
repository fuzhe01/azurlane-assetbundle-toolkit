"""诊断 wuzang_3 的 palette① 为什么红：读 cycle 前后的真实数值。"""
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
    var s = window.__l2HudCollect ? window.__l2HudCollect() : null;
    var p = s && s.palette;
    o.hudPaletteNullish = !p;
    o.paletteStateRaw = (typeof window.__l2PaletteState === 'function')
                        ? window.__l2PaletteState() : 'no-exit';
    o.paletteDbg = window.__l2PaletteDbg || null;

    var m = window.__l2ApplyModel || (window.__l2ModelRef && window.__l2ModelRef());
    var c = m && m.internalModel && m.internalModel.coreModel;
    o.count = c ? c.getParameterCount() : null;

    if(p && p.axisIds && p.axisIds.length && c){
      var ax = p.axisIds[0];
      o.axis = ax;
      var pi = c.getParameterIndex(ax);
      o.pi = pi;
      o.piValid = (pi >= 0 && pi < o.count);
      if(o.piValid){
        o.v0 = c.getParameterValueByIndex(pi);
        o.cycleRet = (typeof p.cycle === 'function') ? p.cycle(ax) : 'no-cycle';
        o.v1 = c.getParameterValueByIndex(pi);
        o.changed = Math.abs(o.v1 - o.v0) > 1e-9;
        /* axis 的 min/max */
        try{
          o.axMax = c.getParameterMaximumValue(pi);
          o.axMin = c.getParameterMinimumValue(pi);
        }catch(e){}
        /* HUD 侧的 values */
        o.hudValues = p.values;
      }
    }
  }catch(e){ o.err = String(e && e.stack || e).slice(0,300); }
  return JSON.stringify(o);
})()
"""

port = 20200
prof = os.path.join(os.environ.get('TEMP', '.'), 'edge_wz_%d' % port)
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

    time.sleep(20)
    with urllib.request.urlopen('http://127.0.0.1:%d/json/list' % port, timeout=3) as r:
        lst = json.loads(r.read().decode('utf-8'))
    gp = [x for x in lst if 'gallery_v2' in str(x.get('url', ''))
          and x.get('webSocketDebuggerUrl')]
    ws = websocket.create_connection(gp[0]['webSocketDebuggerUrl'], timeout=25, max_size=None)
    try:
        # 切 tab
        ws.send(json.dumps({'id': 1, 'method': 'Runtime.evaluate',
                            'params': {'expression':
                                       "(function(){var t=document.getElementById('mTabs');"
                                       "for(var i=0;i<t.children.length;i++){var c=t.children[i];"
                                       "if(c.dataset&&c.dataset.k==='live2d'){c.click();return 1}}return 0})()",
                                       'returnByValue': True}}))
        while True:
            m = json.loads(ws.recv())
            if m.get('id') == 1:
                break
        time.sleep(15)
        ws.send(json.dumps({'id': 2, 'method': 'Runtime.evaluate',
                            'params': {'expression': PROBE, 'returnByValue': True}}))
        while True:
            m = json.loads(ws.recv())
            if m.get('id') == 2:
                v = m.get('result', {}).get('result', {}).get('value')
                break
    finally:
        try:
            ws.close()
        except Exception:
            pass

    print('=== wuzang_3 palette 诊断 ===')
    try:
        d = json.loads(v)
    except Exception:
        print('  解析失败:', str(v)[:200])
        sys.exit(1)
    for k in ['hudPaletteNullish', 'count', 'axis', 'pi', 'piValid', 'v0', 'cycleRet',
              'v1', 'changed', 'axMin', 'axMax', 'err']:
        if k in d:
            print('  %-18s %r' % (k, d[k]))
    print('  paletteStateRaw :', json.dumps(d.get('paletteStateRaw'), ensure_ascii=False)[:250])
    print('  paletteDbg      :', json.dumps(d.get('paletteDbg'), ensure_ascii=False)[:200])
    print('  hudValues       :', json.dumps(d.get('hudValues'), ensure_ascii=False)[:200])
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
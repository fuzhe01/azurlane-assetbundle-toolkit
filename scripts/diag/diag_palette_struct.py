"""诊断 palette 判据为何红：读三个模型的 palette 实际结构。"""
import json
import os
import subprocess
import sys
import time
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import websocket

ROOT = r'D:\azurlane-assetbundle-toolkit'
EDGE = r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
BASE = 'http://127.0.0.1:8777/gallery_v2/index.html'

PROBE = r"""
(function(){
  var out = {};
  try{
    var s = window.__l2HudCollect ? window.__l2HudCollect() : null;
    if(!s) return JSON.stringify({err:'no-hud'});
    out.skinKey = s.skinKey;
    out.mountedFor = window.__l2PaletteMountedFor || null;
    out.paletteRaw = (typeof window.__l2PaletteState === 'function')
                   ? window.__l2PaletteState() : 'no-exit';
    var p = s.palette;
    out.readPalette = p ? {
      axesType: typeof p.axes,
      axesVal: p.axes,
      axisIdsIsArr: Array.isArray(p.axisIds),
      axisIdsN: (p.axisIds||[]).length,
      valuesN: Object.keys(p.values||{}).length,
      count: p.count,
      form: p.form,
      model: p.model
    } : null;
    /* core 里的色轴与 BANZI */
    var m = window.__l2ApplyModel || (window.__l2ModelRef && window.__l2ModelRef());
    var core = m && m.internalModel && m.internalModel.coreModel;
    if(core && core.getParameterIndex){
      out.banziIdx = core.getParameterIndex('BANZI');
      out.axisIdx = ['touch_drag11','touch_drag12','touch_drag13','touch_drag14']
        .map(function(n){ return [n, core.getParameterIndex(n)]; });
    }
    out.paletteDbg = window.__l2PaletteDbg || null;
  }catch(e){ out.err = String(e).slice(0,200); }
  return JSON.stringify(out);
})()
"""


def probe(model, port):
    prof = os.path.join(os.environ.get('TEMP', '.'), 'edge_pp_%d' % port)
    os.makedirs(prof, exist_ok=True)
    url = '%s?ship=%s&_t=%d' % (BASE, model, int(time.time()))
    proc = subprocess.Popen(
        [EDGE, '--headless=new', '--remote-debugging-port=%d' % port,
         '--remote-allow-origins=*', '--user-data-dir=' + prof,
         '--no-first-run', '--no-default-browser-check',
         '--noerrdialogs', '--do-not-de-elevate',
         '--disable-background-timer-throttling',
         '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
         '--window-size=1400,900', url],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    for _ in range(40):
        time.sleep(1)
        try:
            with urllib.request.urlopen('http://127.0.0.1:%d/json/list' % port, timeout=3) as r:
                lst = json.loads(r.read().decode('utf-8'))
            if [x for x in lst if 'gallery_v2' in str(x.get('url', ''))]:
                break
        except Exception:
            pass

    # 等模型 + palette
    time.sleep(45)
    out = None
    for _ in range(1):
        try:
            with urllib.request.urlopen('http://127.0.0.1:%d/json/list' % port, timeout=3) as r:
                lst = json.loads(r.read().decode('utf-8'))
            gp = [x for x in lst if 'gallery_v2' in str(x.get('url', ''))
                  and x.get('webSocketDebuggerUrl')]
            if gp:
                ws = websocket.create_connection(gp[0]['webSocketDebuggerUrl'],
                                                timeout=20, max_size=None)
                try:
                    # 先切 tab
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
                    time.sleep(12)
                    ws.send(json.dumps({'id': 2, 'method': 'Runtime.evaluate',
                                        'params': {'expression': PROBE,
                                                   'returnByValue': True}}))
                    while True:
                        m = json.loads(ws.recv())
                        if m.get('id') == 2:
                            out = m.get('result', {}).get('result', {}).get('value')
                            break
                finally:
                    try:
                        ws.close()
                    except Exception:
                        pass
        except Exception:
            pass

    try:
        if proc.poll() is None:
            proc.kill()
    except Exception:
        pass
    subprocess.run(['cmd', '/c', 'taskkill', '/F', '/T', '/PID', str(proc.pid)],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    import shutil
    shutil.rmtree(prof, ignore_errors=True)
    return out


for i, m in enumerate(['aerbien_3', 'wuzang_3'], 1):
    print()
    print('=' * 70)
    print(m)
    print('=' * 70)
    r = probe(m, 18930 + i)
    if not r:
        print('  超时')
        continue
    try:
        d = json.loads(r)
    except Exception:
        print('  解析失败:', str(r)[:200])
        continue
    for k, v in d.items():
        print('  %-14s %s' % (k, json.dumps(v, ensure_ascii=False)[:180]))
"""P2 分屏线决断：实测 ougen_8 的 splitScreenX 是否落在画布内。

## 目标（用户目标里的「P2 分屏线决断」）
```
ougen_8 的分屏线：游戏内可拖、SIREN 可拖、我们不行
PLAN_split_unify_20261130.md §2.2 说根因是 V2S 坐标系口径错：
  const V2S=(vx)=> r.left + mdl.x + (vx + cux/2) * ppu * s;
                                    ↑ 顶点是像素，cux/2 是 V 单位，再乘 ppu ⇒ 单位混用
  ⇒ 线的屏幕 x 跑到画布外 ⇒ splitHitAt 的 band 判定永远不命中
但它标注「阳性判据当前 FAIL（可复现）」且「本文件是本轮唯一交付物；index.html 一行未改」

## 本脚本要回答
```
① splitScreenX 返回的屏幕 x 到底在哪？（对比画布 rect）
② 用正确口径算出的 x 在哪？
③ 两者差多少？差多少像素才叫"跑到画布外"？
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
  var o = {};
  try{
    var m = window.__l2ModelRef && window.__l2ModelRef();
    if(!m) return JSON.stringify({err:'no-model'});
    var im = m.internalModel, core = im && im.coreModel;
    if(!core) return JSON.stringify({err:'no-core'});

    var ppu = im.pixelsPerUnit || 1;
    var cux = im.width / ppu;
    var cuy = im.height / ppu;
    o.ppu = ppu; o.imW = im.width; o.imH = im.height;
    o.cux = cux; o.cuy = cuy;

    o.mdl = { x: m.x, y: m.y, sx: m.scale.x };

    /* 画布 rect */
    var cv = document.querySelector('canvas');
    o.canvasRect = cv ? (function(){ var r=cv.getBoundingClientRect();
      return {left:r.left, top:r.top, w:r.width, h:r.height}; })() : null;
    o.canvasCSS = cv ? {w: cv.style.width, h: cv.style.height} : null;
    o.canvasAttr = cv ? {w: cv.width, h: cv.height} : null;

    /* canvasinfo（模型本地像素）*/
    try{
      var ci = (im.originalWidth !== undefined) ? {
        CanvasWidth: im.originalWidth, CanvasHeight: im.originalHeight
      } : null;
      o.originalWH = ci;
    }catch(e){}

    /* 当前 Param373 值 */
    try{
      var pi = core.getParameterIndex('Param373');
      o.piValid = (pi >= 0 && pi < core.getParameterCount());
      o.pi = pi;
      o.val = o.piValid ? core.getParameterValueByIndex(pi) : null;
    }catch(e){ o.pErr = String(e).slice(0,100); }

    /* 页面的 splitScreenX 给什么 */
    try{
      if(typeof window.__l2SplitDbg === 'function'){
        var dbg = window.__l2SplitDbg(300);
        o.splitDbg = dbg;
      }
    }catch(e){ o.dbgErr = String(e).slice(0,150); }

    /* 手动复刻：页面口径 vs 正确口径 */
    try{
      var r = document.querySelector('#l2wrap, .l2wrap') 
            ? document.querySelector('#l2wrap, .l2wrap').getBoundingClientRect()
            : {left:0, top:0};
      var s = m.scale.x;
      /* 页面口径（当前代码）*/
      var vxPixel = 25.34;   /* 文档里遮罩顶点的示例值 */
      o.pageFormula = r.left + m.x + (vxPixel + cux/2) * ppu * s;
      /* 正确口径（顶点当像素，加 CanvasOrigin）*/
      var originX = im.width / 2;   /* = CanvasOriginX */
      o.correctFormula = r.left + m.x + (vxPixel + originX) * s;
      o.diff = o.pageFormula - o.correctFormula;
    }catch(e){ o.calcErr = String(e).slice(0,150); }
  }catch(e){ o.err = String(e && e.stack || e).slice(0,300); }
  return JSON.stringify(o);
})()
"""

port = 20900
prof = os.path.join(os.environ.get('TEMP', '.'), 'edge_split_%d' % port)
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
                    return 'EXC:' + str(r2['exceptionDetails'])[:120]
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
    print('=== ougen_8 分屏线实测 ===')
    try:
        d = json.loads(v)
    except Exception:
        print('  解析失败:', str(v)[:300])
        sys.exit(1)
    for k in ['ppu', 'imW', 'imH', 'cux', 'cuy', 'mdl', 'canvasRect',
              'canvasCSS', 'canvasAttr', 'originalWH', 'pi', 'piValid', 'val',
              'pageFormula', 'correctFormula', 'diff', 'err', 'pErr', 'dbgErr']:
        if k in d:
            print('  %-16s %s' % (k, json.dumps(d[k], ensure_ascii=False)[:140]))
    if d.get('splitDbg'):
        print()
        print('  splitDbg:')
        for row in d['splitDbg']:
            print('    ', json.dumps(row, ensure_ascii=False)[:180])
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
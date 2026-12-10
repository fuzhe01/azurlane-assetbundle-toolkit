"""验证审核员的关键发现：getParameterIndex 对未知名字返回越界索引（不是 -1）。

## 审核员给的证据
```
aerbien_3:      count=759, idx('BANZI')=759, idx('__NOPE__')=760, idx('touch_drag99')=761
feiteliekaer_4: count=478, idx('BANZI')=478, idx('__NOPE__')=479, idx('touch_drag11')=480
wuzang_3:       count=417, idx('BANZI')=5    ← 真索引
```

## 若成立，后果严重
```
① 我所有 `getParameterIndex(...) >= 0` 的存在性判定**全部失效**
② 功能代码 l2d_ambient.js:140 `if (!axes.length || panelIdx < 0) return false;`
   的旁路条件失效 ⇒ 无调色板的模型被"成功挂载" + 写越界索引
   ⇒ 静默无效（这正是 AGENTS.md 6.5 点名的失败形态）
```

## 本脚本
直接读 core 的语义，用真实页面验证。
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
    var m = window.__l2ApplyModel || (window.__l2ModelRef && window.__l2ModelRef());
    var c = m && m.internalModel && m.internalModel.coreModel;
    if(!c) return JSON.stringify({err:'no-core'});
    o.count = c.getParameterCount();
    var names = ['BANZI','touch_drag11','touch_drag12','touch_drag13','touch_drag14',
                 'touch_drag99','__NOPE_SURELY_ABSENT__','ParamAngleX'];
    o.idx = {};
    for(var i=0;i<names.length;i++){
      try{ o.idx[names[i]] = c.getParameterIndex(names[i]); }
      catch(e){ o.idx[names[i]] = 'EXC'; }
    }
    /* 真值：遍历参数表找名字 */
    o.realIdx = {};
    for(var j=0;j<o.count;j++){
      try{
        var nm = c.getParameterId(j);
        if(names.indexOf(nm) >= 0) o.realIdx[nm] = j;
      }catch(e){}
    }
    /* test1: 越界读 */
    try{ o.readOOB = String(c.getParameterValueByIndex(o.count + 1)); }catch(e){ o.readOOB = 'EXC:'+String(e).slice(0,40); }
    /* test2: 越界写是否抛 */
    try{ c.setParameterValueByIndex(o.count + 1, 0.5); o.writeOOB = 'no-throw'; }
    catch(e){ o.writeOOB = 'EXC:'+String(e).slice(0,40); }
    /* test3: 写后读 */
    try{ o.readAfterWrite = String(c.getParameterValueByIndex(o.count + 1)); }catch(e){ o.readAfterWrite='EXC'; }
  }catch(e){ o.err = String(e).slice(0,200); }
  return JSON.stringify(o);
})()
"""


def run(model, port):
    prof = os.path.join(os.environ.get('TEMP', '.'), 'edge_gpi_%d' % port)
    os.makedirs(prof, exist_ok=True)
    url = '%s?ship=%s&_t=%d' % (BASE, model, int(time.time()))
    proc = chrome_tree.launch(
        [EDGE, '--headless=new', '--remote-debugging-port=%d' % port,
         '--remote-allow-origins=*', '--user-data-dir=' + prof,
         '--no-first-run', '--no-default-browser-check',
         '--noerrdialogs', '--do-not-de-elevate',
         '--disable-background-timer-throttling',
         '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
         '--window-size=1400,900', url],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    out = None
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
        time.sleep(40)
        with urllib.request.urlopen('http://127.0.0.1:%d/json/list' % port, timeout=3) as r:
            lst = json.loads(r.read().decode('utf-8'))
        gp = [x for x in lst if 'gallery_v2' in str(x.get('url', ''))
              and x.get('webSocketDebuggerUrl')]
        if gp:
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
                time.sleep(12)
                ws.send(json.dumps({'id': 2, 'method': 'Runtime.evaluate',
                                    'params': {'expression': PROBE, 'returnByValue': True}}))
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
    return out


for i, m in enumerate(['wuzang_3', 'aerbien_3', 'feiteliekaer_4'], 1):
    print()
    print('=' * 72)
    print(m)
    print('=' * 72)
    r = run(m, 19950 + i)
    if not r:
        print('  超时')
        continue
    try:
        d = json.loads(r)
    except Exception:
        print('  解析失败:', str(r)[:200])
        continue
    print('  count      :', d.get('count'))
    print('  realIdx    :', json.dumps(d.get('realIdx'), ensure_ascii=False))
    print('  idx        :')
    for k, v in (d.get('idx') or {}).items():
        cnt = d.get('count') or 0
        try:
            okk = 'REAL' if isinstance(v, int) and 0 <= v < cnt else 'OOB(假)'
        except Exception:
            okk = '?'
        print('    %-26s %-6s %s' % (k, v, okk))
    print('  readOOB    :', d.get('readOOB'))
    print('  writeOOB   :', d.get('writeOOB'))
    print('  readAfter  :', d.get('readAfterWrite'))
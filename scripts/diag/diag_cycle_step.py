"""直接读 P.axes 的真实结构 + 逐行复刻 l2PaletteCycle 找出哪一步返回 null。"""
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
    /* ① 拿 L2PALETTE 本体（不是 __l2PaletteState 的投影） */
    var P = null;
    try{ P = (typeof L2PALETTE !== 'undefined') ? L2PALETTE : null; }catch(e){ o.LErr = String(e); }
    S('L2PALETTE 可见', !!P);
    if(!P){
      /* 走 __l2PaletteState 看投影 */
      S('state投影', window.__l2PaletteState ? window.__l2PaletteState() : 'no-exit');
      return JSON.stringify(o);
    }
    S('P.axes 是否数组', Array.isArray(P.axes));
    S('P.axes.length', P.axes ? P.axes.length : null);
    if(P.axes && P.axes.length){
      var a0 = P.axes[0];
      S('P.axes[0] 类型', typeof a0);
      S('P.axes[0].id', a0 && a0.id);
      S('P.axes[0].idx', a0 && a0.idx);
      S('P.axes[0].min', a0 && a0.min);
      S('P.axes[0].max', a0 && a0.max);
      S('P.axes[0] 全键', a0 ? Object.keys(a0) : null);
    }
    S('P.panelIdx', P.panelIdx);
    S('P.values 键', P.values ? Object.keys(P.values) : null);

    /* ② 复刻 l2PaletteCycle 的每一步 */
    var axisId = (P.axes && P.axes[0]) ? (P.axes[0].id || P.axes[0].param) : null;
    S('axisId', axisId);
    var a = P.axes ? P.axes.find(function(x){ return x && x.id === axisId; }) : null;
    S('find(a) 命中', !!a);
    if(a){
      var cur = P.values[axisId] || 0;
      S('cur', cur);
      S('a.max', a.max);
      S('a.min', a.min);
      var next = cur === 0 ? a.max : (cur === a.max ? a.min : 0);
      S('算出的 next', next);
      S('next 是有限数', typeof next === 'number' && isFinite(next));
      var core = (window.__l2ModelRef && window.__l2ModelRef())
                 ? window.__l2ModelRef().internalModel.coreModel : null;
      S('core 可见', !!core);
      if(core && a.idx >= 0){
        var before = core.getParameterValueByIndex(a.idx);
        S('写前 core 值', before);
        try{
          core.setParameterValueByIndex(a.idx, next);
          S('写入 成功', true);
        }catch(e){ S('写入 抛错', String(e).slice(0,150)); }
        S('写后 core 值', core.getParameterValueByIndex(a.idx));
      }
    }

    /* ③ 实际调一次 cycle，看返回 */
    S('调用前 cycleErr', global.__l2PaletteCycleErr || null);
    S('cycle 返回', (window.__l2PaletteCycle ? window.__l2PaletteCycle(axisId) : 'no-exit'));
    S('调用后 cycleErr', global.__l2PaletteCycleErr || null);
    S('调用后 cycleOk', global.__l2PaletteCycleOk || null);
  }catch(e){ S('EXCEPTION', String(e && e.stack || e).slice(0,300)); }
  return JSON.stringify(o);
})()
"""

port = 20300
prof = os.path.join(os.environ.get('TEMP', '.'), 'edge_wz2_%d' % port)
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
        # 🔴 2026-12-10 修：原来固定等 15s ⇒ 探针跑在导出建立之前
        #   实测 L2PALETTE=false / __l2PaletteState='no-exit'
        #   ⇒ 必须轮询到导出真的在
        mid2 = [10]

        def ev2(expr):
            mid2[0] += 1
            ws.send(json.dumps({'id': mid2[0], 'method': 'Runtime.evaluate',
                                'params': {'expression': expr, 'returnByValue': True}}))
            while True:
                m2 = json.loads(ws.recv())
                if m2.get('id') == mid2[0]:
                    r2 = m2.get('result', {})
                    if r2.get('exceptionDetails'):
                        return 'EXC'
                    return r2.get('result', {}).get('value')

        print('  等 __l2PaletteState 出现...')
        ready = False
        for k in range(40):
            time.sleep(2)
            st = ev2('typeof window.__l2PaletteState')
            if st == 'function':
                # 再等挂载
                mv = ev2('String(window.__l2PaletteMountedFor||"")')
                if mv:
                    print('  就绪 @%ds mountedFor=%s' % ((k + 1) * 2, mv))
                    ready = True
                    break
                if k % 5 == 0:
                    print('    @%ds 导出在但未挂载' % ((k + 1) * 2))
            elif k % 5 == 0:
                print('    @%ds typeof=%s' % ((k + 1) * 2, st))
        if not ready:
            print('  ⚠️ 60s 内未就绪，仍尝试探测')

        v = ev2(PROBE)
    finally:
        try:
            ws.close()
        except Exception:
            pass

    print('=== wuzang_3 l2PaletteCycle 逐步复刻 ===')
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
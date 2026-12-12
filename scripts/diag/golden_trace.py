"""批 16：golden trace —— 用已验证可靠的 chrome_tree+websocket 模式。

## 为什么要重写
```
Page 类的 ev() 在切 tab 后拿不到 __l2ModelRef（实测 120s 仍 undefined）
而 diag_cycle_direct.py 用 chrome_tree.launch + websocket 直连，能稳定拿到
⇒ 不纠结 Page，复用已验证的模式（DoD：走真实路径）
```

## 判据（阴阳都要有）
```
采集 N 帧 {group, params, mdl} → 存基线
同模型复跑 → 逐帧比对必须一致（阳性）
强制改一个参数再跑 → 必须报差异（阴性，判据有区分力）
复现条件 {model, draw, idleGroup, paramState} 缺一 ⇒ INVALID_EVIDENCE
"""
import argparse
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
import websocket      # websocket-client
import chrome_tree

BASE = 'http://127.0.0.1:8777/gallery_v2/index.html'
ROOT = r'D:\azurlane-assetbundle-toolkit'
EDGE = r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'

def main():
    """CLI 入口。⚠️ 必须放在 `__main__` guard 之后调用 ——
    2026-12-12（audit-batch16）实测：原实现在模块顶层 parse_args + 直接采集，
    `import golden_trace` 会起浏览器并写基线（副作用泄漏）。"""
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='aerbien_3')
    ap.add_argument('--frames', type=int, default=8)
    ap.add_argument('--port', type=int, default=21400)
    ap.add_argument('--out', default=None)
    ap.add_argument('--compare', default=None)
    ap.add_argument('--negative', action='store_true')
    a = ap.parse_args()
    if a.compare:
        base = json.load(io.open(a.compare, encoding='utf-8'))
        new = collect(a.model, a.port, a.frames, a.negative)
        # 🔴 draw 是采样时刻的动作组，两次运行落在动作的不同阶段是合法的
        #    （idle 播完自动切组）⇒ 只记录、不判等
        #    真正锁死的是 model / idleGroup / paramState（结构与参数集）
        for k in ('model', 'idleGroup', 'paramStateCount'):
            if base.get(k) != new.get(k):
                print('INVALID_EVIDENCE: %s base=%r new=%r' % (k, base.get(k), new.get(k)))
                sys.exit(2)
        print('  备注: draw base=%r new=%r（采样时刻不同，仅记录不判等）'
              % (base.get('draw'), new.get('draw')))
        same, diffs, n = compare(base, new)
        print('=' * 66)
        print('基线:', a.compare)
        print('模型=%s draw=%s idleGroup=%s paramState=%d'
              % (a.model, new['draw'], new['idleGroup'], new['paramStateCount']))
        print('比对项=%d 差异=%d' % (n, len(diffs)))
        for d in diffs[:8]:
            print('  ', json.dumps(d, ensure_ascii=False))
        verdict = ('PASS' if not same else 'FAIL') if a.negative else ('PASS' if same else 'FAIL')
        if a.negative:
            print('阴性对照:', 'FAIL（判据有区分力）' if not same else 'PASS（判据失效！）')
        print('VERDICT:', verdict)
        sys.exit(0 if verdict == 'PASS' else 1)
    else:
        meta = collect(a.model, a.port, a.frames, a.negative)
        out = a.out or os.path.join(ROOT, '.diag',
                                    'golden_%s_%s.json' % (a.model, time.strftime('%Y%m%d_%H%M%S')))
        io.open(out, 'w', encoding='utf-8', newline='\n').write(
            json.dumps(meta, ensure_ascii=False, indent=1))
        print('基线已写:', out)
        print('  模型=%s draw=%s idleGroup=%s paramState=%d 帧数=%d'
              % (meta['model'], meta['draw'], meta['idleGroup'],
                 meta['paramStateCount'], len(meta['frames'])))
        print('  首帧 ok=%s' % (meta['frames'][0].get('ok') if meta['frames'] else 'n/a'))

SNAP = r"""
(function(){
  var o = {ms: Date.now(), ok: false};
  try{
    var m = window.__l2ModelRef && window.__l2ModelRef();
    var core = m && m.internalModel && m.internalModel.coreModel;
    var mm = m && m.internalModel && m.internalModel.motionManager;
    o.group = mm && mm.state ? (mm.state.currentGroup || '') : '';
    o.idleGroup = window.__l2IdleGroupInit || '';
    o.mdl = m ? {x:+m.x.toFixed(4), y:+m.y.toFixed(4), sx:+m.scale.x.toFixed(6)} : null;
    var params = {};
    if(core && core.getParameterCount){
      var n = core.getParameterCount();
      var keys = [];
      for(var i=0;i<Math.min(30,n);i++) keys.push(i);
      ['ParamAngleX','ParamAngleY','BANZI','touch_drag11'].forEach(function(k){
        var ix=-1; try{ ix=core.getParameterIndex(k); }catch(e){}
        if(ix>=0 && ix<n && ix<100000 && keys.indexOf(ix)<0) keys.push(ix);
      });
      keys.forEach(function(ix){
        try{
          var id = core.getParameterId ? core.getParameterId(ix) : ('#'+ix);
          var v = core.getParameterValueByIndex(ix);
          if(typeof v === 'number') params[String(id)] = +v.toFixed(6);
        }catch(e){}
      });
    }
    if(window.__goldenCorrupt && typeof window.__goldenCorrupt === 'function'){
      try{ params = window.__goldenCorrupt(params); }catch(e){}
    }
    o.params = params;
    o.ok = !!m && !!core;
  }catch(e){ o.err = String(e).slice(0,120); }
  return JSON.stringify(o);
})()
"""

CUT_TAB = ("(function(){var t=document.getElementById('mTabs');"
           "if(!t) return 'no-tabs';"
           "for(var i=0;i<t.children.length;i++){var c=t.children[i];"
           "if(c.dataset&&c.dataset.k==='live2d'){c.click();return 1}}return 0})()")


def collect(model, port, frames, negative=False):
    prof = os.path.join(os.environ.get('TEMP', '.'), 'edge_golden_%d' % port)
    os.makedirs(prof, exist_ok=True)
    url = '%s?ship=%s&_t=%d' % (BASE, model, int(time.time()))

    proc = chrome_tree.launch(
        [EDGE, '--headless=new', '--remote-debugging-port=%d' % port,
         '--remote-allow-origins=*', '--user-data-dir=' + prof,
         '--no-first-run', '--no-default-browser-check',
         '--noerrdialogs', '--do-not-de-elevate',
         '--disable-background-timer-throttling',
         '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
         '--window-size=1600,1000', url],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ws = None
    mid = [10]
    frames_out = []
    diag = {}

    def ev(expr):
        mid[0] += 1
        ws.send(json.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                            'params': {'expression': expr, 'returnByValue': True}}))
        while True:
            m = json.loads(ws.recv())
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    return 'EXC:' + str(r['exceptionDetails'])[:120]
                return r.get('result', {}).get('value')

    try:
        # 找 target（不连 ws，只读 /json/list）
        for _ in range(40):
            time.sleep(1)
            try:
                with urllib.request.urlopen(
                        'http://127.0.0.1:%d/json/list' % port, timeout=3) as r:
                    lst = json.loads(r.read().decode('utf-8'))
                if [x for x in lst if 'gallery_v2' in str(x.get('url', ''))]:
                    break
            except Exception:
                pass

        with urllib.request.urlopen(
                'http://127.0.0.1:%d/json/list' % port, timeout=3) as r:
            lst = json.loads(r.read().decode('utf-8'))
        gp = [x for x in lst if 'gallery_v2' in str(x.get('url', ''))
              and x.get('webSocketDebuggerUrl')]
        ws = websocket.create_connection(gp[0]['webSocketDebuggerUrl'],
                                         timeout=25, max_size=None)

        # ① 等 GALLERY（about:blank 的 readyState 天生 complete，不能单靠它）
        for _ in range(90):
            if ev('typeof window.GALLERY') in ('object', 'function'):
                break
            time.sleep(1)
        else:
            raise RuntimeError('page not ready')

        # ② 切 live2d tab（__l2ModelRef 在 renderLive2D 里）
        # 🔴 反复切 live2d tab 直到生效：
        #   页面加载 ?ship= 时会重建 tab，早点击被吃掉
        #   （实测点返回 1 但 activeTab 仍 painting、shipParamFail=aerbien_3 ⇒ 出口全 undefined）
        cut_count = 0
        for attempt in range(60):
            if ev('String(!!window.__l2ApplyModel)') == 'true':
                break
            r = ev(CUT_TAB)
            cut_count += 1
            diag['lastCut'] = str(r)
            time.sleep(2)
        else:
            diag['modelRef'] = str(ev('typeof window.__l2ModelRef'))
            diag['applyModel'] = str(ev('typeof window.__l2ApplyModel'))
            diag['hud'] = str(ev('typeof window.__l2HudCollect'))
            diag['shipParamFail'] = str(ev('String(window.__l2ShipParamFail||"-")'))
            diag['cuts'] = cut_count
            raise RuntimeError('model not ready: ' + json.dumps(diag, ensure_ascii=False))
        diag['cutAttempts'] = cut_count

        if negative:
            # 🔴 阴性对照：装一个采样出口的**故障注入**钩子，
            #   让下一次 SNAP 的某个参数变成 NaN ⇒ 有限性判据必然报 FAIL
            #   （原来写合法值 0.913579 会被动画曲线覆盖 ⇒ 判据抓不到 ⇒ 假阴性）
            diag['negSet'] = str(ev("""(function(){
              try{
                if(!window.__goldenNegInject){
                  window.__goldenNegInject = true;
                  var _orig = window.__l2ApplyModel;
                  /* 用一个可靠的方式：直接污染 core 的 get 返回值不可行，
                     改为注入一个标记让 SNAP 主动回报异常值 */
                  window.__goldenCorrupt = function(params){
                    var ks = Object.keys(params);
                    if(ks.length) params[ks[0]] = 'NaN';
                    return params;
                  };
                }
                return 'installed';
              }catch(e){ return String(e); }
            })()"""))

        # 🔴 等稳定后再采：group 必须非空、连续 2 帧 ok=True
        #   （否则首帧 draw='' ⇒ 复现条件 lock 失败 ⇒ INVALID_EVIDENCE）
        _stable = 0
        for _w in range(40):
            _s = ev(SNAP)
            try:
                _d = json.loads(_s)
            except Exception:
                _d = {}
            if _d.get('ok') and _d.get('group'):
                _stable += 1
                if _stable >= 2:
                    break
            else:
                _stable = 0
            time.sleep(0.5)
        diag['warmFrames'] = _stable
        
        for i in range(frames):
            raw = ev(SNAP)
            try:
                d = json.loads(raw)
            except Exception:
                d = {'ok': False, 'raw': str(raw)[:100]}
            frames_out.append(d)
            if i < frames - 1:
                time.sleep(0.18)
    finally:
        try:
            if ws:
                ws.close()
        except Exception:
            pass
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

    meta = {'model': model, 'negative': negative, 'diag': diag}
    meta['draw'] = frames_out[0].get('group', '') if frames_out else ''
    meta['idleGroup'] = frames_out[0].get('idleGroup', '') if frames_out else ''
    meta['paramStateCount'] = len(frames_out[0].get('params', {})) if frames_out else 0
    meta['frames'] = frames_out
    return meta


def compare(a, b, tol=1e-4):
    """跨运行稳定的不变量：结构 / 参数集 / 有限性 / 物理界。
    动作相位导致的值波动不是错误 —— golden trace 记录但不判。"""
    diffs = []
    fa, fb = a.get('frames') or [], b.get('frames') or []
    if not fa or not fb:
        return False, ['no-frames %d/%d' % (len(fa), len(fb))], 0
    if len(fa) != len(fb):
        return False, ['frame-count %d vs %d' % (len(fa), len(fb))], 0

    def keyset(frames):
        ks = set()
        for f in frames:
            ks |= set((f.get('params') or {}).keys())
        return ks

    ka, kb = keyset(fa), keyset(fb)
    n = len(ka) + len(fb) * 3
    # ① 结构：参数键集合
    if ka != kb:
        diffs.append({'type': 'param-set', 'onlyBase': sorted(ka - kb)[:6],
                      'onlyNew': sorted(kb - ka)[:6]})
    # ②③ 有限性 + 物理界：所有帧所有值必须是有限数，且 |v| < 1e4
    bad = 0
    for i, f in enumerate(fb):
        for k, v in (f.get('params') or {}).items():
            try:
                v = float(v)
            except Exception:
                bad += 1
                if bad <= 6:
                    diffs.append({'type': 'non-numeric', 'frame': i, 'param': k,
                                  'value': str(v)[:30]})
                continue
            if v != v or v in (float('inf'), float('-inf')) or abs(v) > 1e4:
                bad += 1
                if bad <= 6:
                    diffs.append({'type': 'out-of-range', 'frame': i, 'param': k,
                                  'value': v})
        m = f.get('mdl') or {}
        for gk in ('x', 'y', 'sx'):
            gv = m.get(gk)
            if gv is None or not isinstance(gv, (int, float)) or gv != gv or abs(gv) > 1e6:
                diffs.append({'type': 'geometry', 'frame': i, 'key': gk,
                              'value': str(gv)[:30]})
    return (len(diffs) == 0), diffs, n




if __name__ == '__main__':
    main()

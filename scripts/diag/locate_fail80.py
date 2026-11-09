#!/usr/bin/env python3
"""S823 逐条定位那 14 条 FAIL 的根因（用 uid 指认，不再用重复 id）。

## 14 条 FAIL 分三类（S822 实测）
```
【漏写】6 条：产品没改但真源期望变
  B-STATESET-034@ankeleiqi_4  +10  B-STATESET-028@beilaosenlin_2 +1
  B-STATESET-075@nabulensi_2  +50  B-STATESET-076@nabulensi_2  +100
  B-STATESET-028@yuanchou_3   +1   B-STATESET-030@yuanchou_3   +1
【值不对】6 条：观测到某个非期望值
  B-STATESET-040@baifeng_2  8.70  B-STATESET-066@ougen_8 11.55
  B-STATESET-070@ougen_8    7.00  B-STATESET-044@suweiaitongmeng_3 1.00
  B-STATESET-045@...1.00  B-STATESET-058@...1.00
【多写】2 条：真源期望 0 但产品改了
  B-STATESET-043@tianlangxing_5 -10  B-STATESET-044@tianlangxing_5 -11
```

## 关键区分（决定哪些是产品缺陷、哪些是探针/评估缺陷）
```
「漏写 +0.0000」有两种可能：
  (a) change 通道仍没写（真缺陷）
  (b) 写了但被别的源覆盖（评估时机问题）—— S815 已改播放期采样，可能仍不够

「值不对」也可能：
  (c) 期望值算错（基线取错 / clamp 顺序错）
  (d) 曲线自己产出了该值（confounder 应判 CONFOUNDED 而不是 FAIL）

## 本脚本判据（对每条 FAIL 做三件事）
```
① 读该条 spec 的 trigger/param/expect/confounder
② 运行时播该动作，**逐帧采样该参数**，导出完整轨迹
   ⇒ 若轨迹里出现过期望值 ⇒ 说明"写了但被覆盖"（评估时机）
   ⇒ 若全程没出现 ⇒ 真的没写（产品缺陷）
③ 同时读 __l2ListenerApplied 计数增量 ⇒ 通道有没有被调用
```
"""
import json
import os
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
URL = 'http://127.0.0.1:8778/gallery_v2/index.html'
SPEC = os.path.join(ROOT, 'docs', 'spec', 'behavior_spec_multi.json')
EVAL = os.path.join(ROOT, 'docs', 'spec', 'behavior_eval.json')

# 要定位的 uid（S822 实测的 FAIL）
TARGETS = [
    'B-STATESET-034@ankeleiqi_4',
    'B-STATESET-028@beilaosenlin_2',
    'B-STATESET-075@nabulensi_2',
    'B-STATESET-028@yuanchou_3',
    'B-STATESET-040@baifeng_2',
    'B-STATESET-066@ougen_8',
    'B-STATESET-044@suweiaitongmeng_3',
    'B-STATESET-043@tianlangxing_5',
]


def load_target(uid):
    d = json.load(open(SPEC, encoding='utf-8'))
    specs = d.get('specs') or []
    for s in specs:
        if isinstance(s, dict) and s.get('uid') == uid:
            return s
    return None


def main():
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait
    import json as _j

    # 先离线读 spec
    print('=' * 96)
    print('S823 逐条定位 FAIL 根因')
    print('=' * 96)
    todo = []
    for uid in TARGETS:
        s = load_target(uid)
        if not s:
            print('  %s ⇒ **spec 里找不到该 uid**' % uid)
            continue
        i = s.get('input') or {}
        e = s.get('expect') or {}
        print('\n[%s]' % uid)
        print('  trigger_group=%r param=%r' % (i.get('trigger_group'), i.get('param')))
        print('  op_kind=%r delta=%r range=%r' % (e.get('op_kind'), e.get('delta'), e.get('range')))
        print('  observe_after=%r' % e.get('observe_after'))
        cf = s.get('confounder') or {}
        print('  confounder.kind=%r explains=%r' % (cf.get('kind'), cf.get('explains')))
        todo.append((uid, s))

    print('')
    print('=' * 96)
    print('运行时逐条采样（每模型）：找"轨迹里是否出现过期望值"')
    print('=' * 96)

    # 按模型分组，一个浏览器实例测一个模型
    by_model = {}
    for uid, s in todo:
        by_model.setdefault(s.get('model'), []).append((uid, s))

    results = {}
    for model, items in by_model.items():
        print('\n### 模型 %s（%d 条）' % (model, len(items)))
        port = 14240 + (abs(hash(model)) % 500)
        prof = os.path.join(ROOT, '.diag', 's823_%d' % port)
        os.makedirs(prof, exist_ok=True)
        proc = CT.launch([P.chrome_or_die(), '--headless=new',
                          '--remote-debugging-port=%d' % port,
                          '--remote-allow-origins=*',
                          '--user-data-dir=%s' % prof, '--no-first-run',
                          '--no-default-browser-check',
                          '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                          '--autoplay-policy=no-user-gesture-required',
                          '--window-size=1400,1000',
                          '--disable-background-timer-throttling',
                          URL + '?ship=' + model],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        ws = None
        for _ in range(80):
            try:
                tabs = _j.load(urllib.request.urlopen(
                    'http://127.0.0.1:%d/json' % port, timeout=5))
                tt = [x['webSocketDebuggerUrl'] for x in tabs
                      if 'gallery_v2' in x.get('url', '')
                      and x.get('webSocketDebuggerUrl')]
                if tt:
                    ws = websocket.create_connection(tt[0], timeout=200,
                                                     max_size=None)
                    break
            except Exception:
                pass
            time.sleep(0.5)
        if ws is None:
            print('  ❌ CDP 连不上，跳过该模型')
            CT.kill_tree(proc.pid, profile=prof)
            continue
        mid = [0]

        def ev(expr, t=180):
            mid[0] += 1
            ws.send(_j.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                              'params': {'expression': expr,
                                         'returnByValue': True,
                                         'awaitPromise': True}}))
            end = time.time() + t
            while time.time() < end:
                m = _j.loads(ws.recv())
                if m.get('id') == mid[0]:
                    r = m.get('result', {})
                    if r.get('exceptionDetails'):
                        d = (r['exceptionDetails'] or {}).get('exception') or {}
                        return 'EXC:' + str(d.get('description') or '')[:220]
                    return r.get('result', {}).get('value')
            return 'TIMEOUT'

        ok, _, _ = cdp_wait.wait_ready(ev, URL + '?ship=' + model, budget=240)
        for _ in range(160):
            time.sleep(0.7)
            if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
                break
        time.sleep(6.5)

        for uid, s in items:
            i = s.get('input') or {}
            e = s.get('expect') or {}
            gtrig = i.get('trigger_group')
            pid = i.get('param')
            want = None
            if e.get('op_kind') == 'relative':
                want = 'delta=%s' % e.get('delta')
            elif e.get('value') is not None:
                want = 'value=%s' % e.get('value')
            R = """(()=>{return new Promise(function(res){
              const t=ms=>new Promise(r=>setTimeout(r,ms));
              (async()=>{
              try{
                const c=window.__l2CoreRef&&window.__l2CoreRef();
                const im=window.__l2ModelRef&&window.__l2ModelRef().internalModel;
                const mm=im&&im.motionManager;
                if(!c||!mm) return res(JSON.stringify({err:'no core/mm'}));
                const PID=%s, G=%s;
                const ix=c.getParameterIndex(PID);
                if(ix<0) return res(JSON.stringify({err:'param NOT_FOUND: '+PID}));
                const rd=function(){ return +c.getParameterValueByIndex(ix).toFixed(4); };
                const cnt=function(){ return Number(window.__l2ListenerApplied||0); };
                const out={pid:PID, grp:G, before:rd(), cntBefore:cnt(), trace:[]};
                /* ═══ 🔴 S823b 修：原用 mm.startMotion **绕过了产品的 play()** ═══
                   ## 缺陷（S823 实测）
                   ```
                   6 个模型全部「__l2ListenerApplied 增量 0」
                   ⇒ 而 anninvwang_2 用 __l2play 时增量是 1
                   ⇒ 根因：startMotion **不经过 play()** ⇒ **通道 1 从未发出**
                   ```
                   ## 项目已有明文规定（eval_behavior_spec.py L14）
                   ```
                   「**绝不**直接 mm.startMotion —— 那会绕过页面自己的 play()」
                   ⇒ 我违反了这条已知规则
                   ```
                   ## 判据
                   ```
                   验产品机制必须走 __l2play（页面出口），不能用底层 startMotion
                   ```*/
                const _playFn=(typeof window.__l2play==='function')?window.__l2play:null;
                if(_playFn){ try{ out.playRet=!!_playFn(G); }catch(e){ out.err2='play:'+e.message; } }
                else { out.err2='NO __l2play'; try{ mm.startMotion(G,0,3); }catch(e){} }
                const t0=performance.now();
                for(let k=0;k<40;k++){
                  const el=Math.round(performance.now()-t0);
                  out.trace.push({ms:el, v:rd(), g:String((mm.state&&mm.state.currentGroup)||'')});
                  await t(350);
                }
                out.after=rd(); out.cntAfter=cnt();
                out.min=Math.min.apply(null,out.trace.map(x=>x.v));
                out.max=Math.max.apply(null,out.trace.map(x=>x.v));
                res(JSON.stringify(out));
              }catch(e){res(JSON.stringify({err:String(e&&e.message||e)}));}
              })();
            });})()""" % (_j.dumps(pid), _j.dumps(gtrig))
            raw = ev(R, 60)
            try:
                d = json.loads(raw) if isinstance(raw, str) else {}
            except Exception:
                d = {}
            results[uid] = d
            print('  [%s]' % uid)
            if d.get('err'):
                print('     ⚠️ %s' % d['err']); continue
            tr = d.get('trace') or []
            print('     pid=%s grp=%s  期望(%s)' % (d.get('pid'), d.get('grp'), want))
            print('     before=%s  after=%s  min=%s max=%s'
                  % (d.get('before'), d.get('after'), d.get('min'), d.get('max')))
            print('     通道计数 %s → %s（增量 %s）'
                  % (d.get('cntBefore'), d.get('cntAfter'),
                     (d.get('cntAfter') or 0) - (d.get('cntBefore') or 0)))
            if tr:
                span = max(1, len(tr) // 10)
                print('     轨迹(抽10): %s' % [x.get('v') for x in tr[::span]][:12])

        ws.close()
        CT.kill_tree(proc.pid, profile=prof)
        time.sleep(1.0)

    json.dump(results, open(os.path.join(ROOT, '.diag', 's823_fail_trace.json'),
                            'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('')
    print('=' * 96)
    print('⇒ 明细已存 .diag/s823_fail_trace.json（含完整轨迹）')
    print('=' * 96)
    return 0


if __name__ == '__main__':
    sys.exit(main())
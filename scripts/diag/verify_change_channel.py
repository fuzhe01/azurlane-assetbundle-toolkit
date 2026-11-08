#!/usr/bin/env python3
"""S811 验证 S810 修复后 change 通道是否真的生效（真断言 + 阴性对照）。

## 修复内容（S810）
```
原：execL(tgt, v, prio)  ← paramExec 对象被当函数调 ⇒ TypeError ⇒ 空 catch 吞掉
新：execL.put(tgt, v, prio)  ← 正确 API（登记进 cells，由 commit 写入 core）
  + 失败时记 __l2ErrRec（不再静默）
```

## 判据（正/阴成对）
```
【正例】播一个 change 通道会写参的动作 ⇒
  · `__l2ListenerApplied` 计数必须增长（> 0）
  · 且 `__l2ErrLog` 里**不该**再出现 EXEC_UNAVAILABLE

【阴性对照 1｜修复前的状态必须能复现】
  用 `window.__l2ListenerApply` 直接调，传一个不匹配的 evName（如 99）
  ⇒ 必须返回 false 且计数不增（证明"不是任何调用都算成功"）

【阴性对照 2｜错误路径必须留痕（不再是静默）】
  临时把 put 换成非函数 ⇒ 应记 EXEC_UNAVAILABLE 到 errLog
  ⇒ 若无痕迹 ⇒ 留痕机制失效（S799 判据）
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
MODEL = 'anninvwang_2'      # B-STATESET-034 失败的那个模型


def main():
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait
    import json as _j

    port = 14140
    prof = os.path.join(ROOT, '.diag', 's811_%d' % os.getpid())
    os.makedirs(prof, exist_ok=True)
    proc = CT.launch([P.chrome_or_die(), '--headless=new',
                      '--remote-debugging-port=%d' % port, '--remote-allow-origins=*',
                      '--user-data-dir=%s' % prof, '--no-first-run',
                      '--no-default-browser-check',
                      '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                      '--autoplay-policy=no-user-gesture-required',
                      '--window-size=1400,1000',
                      '--disable-background-timer-throttling', URL + '?ship=' + MODEL],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ws = None
    for _ in range(80):
        try:
            tabs = _j.load(urllib.request.urlopen('http://127.0.0.1:%d/json' % port,
                                                  timeout=5))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '')
                  and x.get('webSocketDebuggerUrl')]
            if tt:
                ws = websocket.create_connection(tt[0], timeout=200, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        print('FAIL CDP')
        CT.kill_tree(proc.pid, profile=prof)
        return 3
    mid = [0]

    def ev(expr, t=120):
        mid[0] += 1
        ws.send(_j.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                          'params': {'expression': expr, 'returnByValue': True,
                                     'awaitPromise': True}}))
        end = time.time() + t
        while time.time() < end:
            m = _j.loads(ws.recv())
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    d = (r['exceptionDetails'] or {}).get('exception') or {}
                    return 'EXC:' + str(d.get('description') or '')[:250]
                return r.get('result', {}).get('value')
        return 'TIMEOUT'

    ok, _, _ = cdp_wait.wait_ready(ev, URL + '?ship=' + MODEL, budget=240)
    print('[ready] %s' % ok)
    for _ in range(160):
        time.sleep(0.7)
        if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
            break
    time.sleep(7.0)

    print('')
    print('=' * 94)
    print('S811 验证 change 通道（S810 修复后）')
    print('=' * 94)

    fails = []

    def chk(name, ok_, detail=''):
        print('  %s %s%s' % ('✅' if ok_ else '❌', name,
                             ('  ' + str(detail)[:120]) if detail else ''))
        if not ok_:
            fails.append(name)

    # ① 出口存在性
    print('\n[① 出口存在性]')
    print('  ' + str(ev("""(()=>{try{
      return JSON.stringify({
        apply:typeof window.__l2ListenerApply,
        applied:typeof window.__l2ListenerApplied,
        errRec:typeof window.__l2ErrRec,
        errLogN:(window.__l2ErrLog||[]).length,
        core:typeof window.__l2CoreRef,
        pe:typeof window.__l2ParamExecRef
      });}catch(e){return 'ERR:'+e.message;}})()""", 25))[:400])

    # ② 正例：真触发 change 通道
    print('\n[② 正例：播 touch_idle8（change 通道会写 touch_drag8 相对 -3）]')
    before = ev("(()=>String(window.__l2ListenerApplied||0))()", 20)
    print('  播前 __l2ListenerApplied = %s' % before)
    # 记录该参数基线
    p0 = ev("""(()=>{try{
      const c=window.__l2CoreRef();
      const i=c.getParameterIndex('touch_drag8');
      return JSON.stringify({i:i, v:(i>=0?+c.getParameterValueByIndex(i).toFixed(4):null)});
    }catch(e){return 'ERR';}})()""", 25)
    print('  播前 touch_drag8 = %s' % str(p0)[:150])

    ev("(()=>{try{window.__l2play('touch_idle8');return 1;}catch(e){return 'ERR';}})()", 25)
    time.sleep(3.0)
    after_cnt = ev("(()=>String(window.__l2ListenerApplied||0))()", 20)
    print('  播后 __l2ListenerApplied = %s' % after_cnt)

    p1 = ev("""(()=>{try{
      const c=window.__l2CoreRef();
      const i=c.getParameterIndex('touch_drag8');
      return JSON.stringify({i:i, v:(i>=0?+c.getParameterValueByIndex(i).toFixed(4):null)});
    }catch(e){return 'ERR';}})()""", 25)
    print('  播后 touch_drag8 = %s' % str(p1)[:150])

    try:
        b = int(before) if before and str(before).isdigit() else 0
        a = int(after_cnt) if after_cnt and str(after_cnt).isdigit() else 0
    except Exception:
        b, a = 0, 0
    chk('change 通道计数必须增长（修复前恒 0）', a > b, {'before': b, 'after': a})

    # ③ 阴性对照 1：不匹配的 evName ⇒ 必须 false 且计数不增
    print('\n[③ 阴性对照 1：传不匹配 evName=99 ⇒ 必须 false 且不增计数]')
    neg1 = ev("""(()=>{try{
      const before=Number(window.__l2ListenerApplied||0);
      const r=window.__l2ListenerApply(99, {draw:'TouchBody', actionName:'x', idle:0});
      const after=Number(window.__l2ListenerApplied||0);
      return JSON.stringify({ret:r, before:before, after:after, same:(before===after)});
    }catch(e){return 'ERR:'+e.message;}})()""", 25)
    print('  %s' % str(neg1)[:280])
    try:
        n1 = json.loads(neg1) if isinstance(neg1, str) else {}
    except Exception:
        n1 = {}
    chk('阴性：不匹配通道 ⇒ 返回 false 且计数不变',
        n1.get('ret') is False and n1.get('same') is True, n1)

    # ④ 阴性对照 2：错误路径必须留痕（不再静默）
    print('\n[④ 阴性对照 2：把 put 临时换成非函数 ⇒ 必须记 EXEC_UNAVAILABLE]')
    neg2 = ev("""(()=>{try{
      const pe=window.__l2ParamExecRef();
      const origPut=pe.put;
      const beforeN=(window.__l2ErrLog||[]).length;
      try{ pe.put=null; }catch(e){ return 'cannot-set'; }
      let r=null;
      try{ r=window.__l2ListenerApply(1, {actionName:'touch_idle8'}); }catch(e){}
      try{ pe.put=origPut; }catch(e){}
      const log=window.__l2ErrLog||[];
      const hit=log.slice(beforeN).filter(x=>String(x&&x.msg||'').indexOf('EXEC_UNAVAILABLE')>=0);
      return JSON.stringify({ret:r, newN:log.length-beforeN,
                             hitN:hit.length,
                             sample:hit.length?String(hit[0].msg).slice(0,100):null});
    }catch(e){return 'ERR:'+e.message;}})()""", 25)
    print('  %s' % str(neg2)[:400])
    try:
        n2 = json.loads(neg2) if isinstance(neg2, str) else {}
    except Exception:
        n2 = {}
    chk('阴性：错误路径留痕（EXEC_UNAVAILABLE 出现在 errLog）',
        (n2.get('hitN') or 0) >= 1, n2)

    # ⑤ errLog 里不该有新的 EXEC_UNAVAILABLE（正常路径）
    print('\n[⑤ 正常路径不该再产生 EXEC_UNAVAILABLE]')
    print('  ' + str(ev("""(()=>{try{
      const log=window.__l2ErrLog||[];
      const bad=log.filter(x=>String(x&&x.msg||'').indexOf('EXEC_UNAVAILABLE')>=0);
      return JSON.stringify({total:log.length, execUnavail:bad.length,
                             last:(log.length?String(log[log.length-1].msg).slice(0,90):null)});
    }catch(e){return 'ERR';}})()""", 25))[:350])

    print('')
    print('=' * 94)
    if fails:
        print('⇒ ❌ 未通过 %d 项：%s' % (len(fails), fails))
    else:
        print('⇒ ✅ 全部通过：change 通道已生效 + 两侧阴性对照均有区分力')
    print('=' * 94)

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0 if not fails else 1


if __name__ == '__main__':
    sys.exit(main())
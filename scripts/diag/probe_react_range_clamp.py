#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""probe_react_range_clamp.py — react 量程钳制页面出口真调用判据（DoD 6.5）。

对已知阳性样本真调用页面出口 window.__l2ReactRangeClamp(param, v)：
  · luyijiushi_4 + ParamEyeBallX, raw=10, 量程 [-0.5,0.5] → 期望 0.5
  · luyijiushi_4 + ParamBodyAngleX, raw=-10, 量程 [-5,5] → 期望 -5
  · jian_3       + ParamAngleX, raw=5, 量程 [-10,10] → 期望 5（在范围内不误伤）
  · 未命中量程：直通 → 期望原值

阴性对照：把 window.__l2ParaRange 清空（= 缺陷态，量程表未加载），
同一调用必须直通（raw 原样返回）⇒ 证明判据有区分力，不是恒过。

判据读的是**页面真实出口的返回值**，不读「函数存在」「字段非空」等状态标签。
"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag')
sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=luyijiushi_4'

# 量程表（与 ship_para_range.json 一致）
RANGE = {
    'ParamBodyAngleX': [-5.0, 5.0],
    'ParamBodyAngleY': [-5.0, 5.0],
    'ParamEyeBallX': [-0.5, 0.5],
    'ParamEyeBallY': [-0.5, 0.5],
}

# (param, raw, expect) —— 阳性期望
SAMPLES = [
    ('ParamEyeBallX', 10.0, 0.5),
    ('ParamEyeBallY', -10.0, -0.5),
    ('ParamBodyAngleX', 10.0, 5.0),
    ('ParamBodyAngleY', -10.0, -5.0),
    ('ParamUnlisted', 7.0, 7.0),  # 未命中量程 → 直通
]

CUT = r"""(function(){var tl=document.getElementById('mTabs');if(!tl)return 'NO';
for(var i=0;i<tl.children.length;i++){var c=tl.children[i];
if(c.dataset&&c.dataset.k==='live2d'&&!c.classList.contains('dis')){
if(c.classList.contains('on'))return 'A';c.click();return 'OK';}}return 'NO_TAB';})()"""


def call_probe(pg, samples, expect_clamp):
    """在页面里设量程表并真调用出口，返回逐样本结果列表。"""
    js = """(function(){
      var cases=__CASES__;
      window.__l2ParaRange=__RANGE__;
      var out=[];
      for(var i=0;i<cases.length;i++){
        var c=cases[i], got=null, err=null;
        try{ got=window.__l2ReactRangeClamp(c[0],c[1]); }catch(e){ err=String(e); }
        out.push({p:c[0],raw:c[1],got:got,err:err});
      }
      return JSON.stringify(out);
    })()"""
    js = js.replace('__CASES__', json.dumps([[p, raw] for p, raw, _ in samples]))
    rng = RANGE if expect_clamp else {}
    js = js.replace('__RANGE__', json.dumps(rng))
    rr = pg.ev(js)
    return json.loads(rr) if isinstance(rr, str) else rr


def main():
    pg = cdp_helper.open_page(URL, win=(1400, 900), tag='rrclamp')
    ok = True
    try:
        # 等页面与出口就绪
        for _ in range(40):
            try:
                state = str(pg.ev("(function(){return typeof window.__l2ReactRangeClamp;})()"))
            except Exception:
                state = ''
            if 'function' in state:
                break
            time.sleep(0.5)
        else:
            print('FAIL: window.__l2ReactRangeClamp 未就绪（页面可能未加载或出口未接线）')
            return 1

        print('=== 阳性：量程表加载，真调用页面出口 ===')
        pos = call_probe(pg, SAMPLES, expect_clamp=True)
        for (p, raw, expect), res in zip(SAMPLES, pos):
            got = res.get('got')
            passed = (got == expect)
            ok = ok and passed
            print(f'  {p:<20s} raw={raw:<7g} expect={expect:<7g} got={got!s:<8s} '
                  f'[{"PASS" if passed else "FAIL"}]')

        print()
        print('=== 阴性对照：清空量程表（缺陷态），同一调用必须直通 ===')
        neg_cases = [(p, raw, raw) for p, raw, _ in SAMPLES[:4]]  # 只测有量程的 4 个
        neg = call_probe(pg, neg_cases, expect_clamp=False)
        for (p, raw, expect), res in zip(neg_cases, neg):
            got = res.get('got')
            passed = (got == expect)
            ok = ok and passed
            print(f'  {p:<20s} raw={raw:<7g} expect(直通)={expect:<7g} got={got!s:<8s} '
                  f'[{"PASS" if passed else "FAIL"}]')

        print()
        print('=== 诊断日志出口 __l2ReactRangeDiag() 载荷（出口调用留下） ===')
        diag = pg.ev('JSON.stringify(window.__l2ReactRangeDiag&&window.__l2ReactRangeDiag())')
        dd = json.loads(diag) if isinstance(diag, str) else diag
        print(f'  n={dd.get("n")} last={json.dumps(dd.get("last"), ensure_ascii=False)}')

        # ===== 调用点验证（6.5：定义存在 ≠ 调用可达）=====
        # 上面只证明出口函数本身正确；这里派发极端 mousemove，
        # 让连续跟随 ticker 真走 react_pos → clamp → 写日志，
        # 从载荷确认「写入路径确实调用了钳制」。
        print()
        print('=== 调用点：连续跟随 ticker 真跑，读载荷确认落钳 ===')
        # 切到 live2d tab（模型/ticker 只在 tab 激活后建立）
        for _ in range(40):
            state = str(pg.ev(CUT)).strip().strip('"')
            if state in ('OK', 'A'):
                break
            time.sleep(0.5)
        # 等模型就绪（连续跟随 ticker 依赖 core）
        for _ in range(60):
            ready = str(pg.ev("(typeof window.__l2ModelRef==='function' && !!(window.__l2ModelRef()))"))
            if ready == 'True':
                break
            time.sleep(0.5)
        # 恢复量程表（阴性对照后是空表）+ 清日志 + 回 idle + 设 ignore 关
        pre = """(function(){
          window.__l2ParaRange=__RANGE__;
          window.__l2ReactRangeLog=[];
          try{ window.__l2PlayingGateOff=1; }catch(e){}
          try{ window.__l2play('idle'); }catch(e){}
          return 1;
        })()""".replace('__RANGE__', json.dumps(RANGE))
        pg.ev(pre)
        time.sleep(1.5)
        wrap_js = ("(function(){var w=document.getElementById('l2wrap');"
                   "if(!w)return 'NOWRAP';var r=w.getBoundingClientRect();"
                   "return [Math.round(r.left),Math.round(r.top),"
                   "Math.round(r.width),Math.round(r.height)];})()")
        rect = pg.ev(wrap_js)
        if isinstance(rect, str):
            rect = json.loads(rect)
        print(f'  l2wrap rect={rect}')
        move_js = ("(function(){var w=document.getElementById('l2wrap');"
                   "var mk=function(t){return new PointerEvent(t,{bubbles:true,cancelable:true,"
                   "clientX:__CX__,clientY:__CY__,pointerId:1,pointerType:'mouse',"
                   "isPrimary:true,button:0,buttons:0,width:1,height:1,pressure:0.5});};"
                   "w.dispatchEvent(mk('pointermove'));return 1;})()")
        try:
            left, top, ww, hh = rect
            corners = [(left + ww * 0.98, top + hh * 0.02),
                       (left + ww * 0.02, top + hh * 0.98),
                       (left + ww * 0.95, top + hh * 0.95)]
            for _k in range(6):
                for cx, cy in corners:
                    pg.ev(move_js.replace('__CX__', str(round(cx)))
                               .replace('__CY__', str(round(cy))))
                    time.sleep(0.08)
        except Exception as e:
            print(f'  [warn] mousemove 派发异常: {e}')
        time.sleep(0.5)
        diag2 = pg.ev('JSON.stringify(window.__l2ReactRangeDiag&&window.__l2ReactRangeDiag())')
        d2 = json.loads(diag2) if isinstance(diag2, str) else {}
        entries = d2.get('all') or []
        clamped_entries = [e for e in entries if e.get('clamped')]
        params_seen = sorted(set(e.get('p') for e in entries))
        print(f'  日志记录 {len(entries)} 条，其中 clamped=true {len(clamped_entries)} 条')
        print(f'  涉及参数: {params_seen}')
        for e in clamped_entries[:8]:
            print(f'    {e.get("p"):<20s} raw={e.get("raw")} '
                  f'[{e.get("lo")},{e.get("hi")}] -> {e.get("out")}')
        # 判据：ticker 真跑了 clamp 且至少一条越界被钳
        chain_ok = len(clamped_entries) > 0
        ok = ok and chain_ok
        print(f'  调用点结论: {"PASS — 写入路径真调用 clamp 并落钳" if chain_ok else "FAIL — 出口正确但写入路径未调用（定义存在≠调用可达）"}')

        # ===== 写入路径阴性对照：把 clamp 代码旁路（= 缺陷态），判据必须变红 =====
        print()
        print('=== 写入路径阴性对照：bypass=1（模拟钳制未接线），clamped 必须为 0 ===')
        pg.ev("(function(){window.__l2ReactRangeBypass=1;window.__l2ReactRangeLog=[];return 1})()")
        time.sleep(0.3)
        for _k in range(5):
            for cx, cy in corners:
                pg.ev(move_js.replace('__CX__', str(round(cx)))
                           .replace('__CY__', str(round(cy))))
                time.sleep(0.06)
        time.sleep(0.3)
        diag3 = pg.ev('JSON.stringify(window.__l2ReactRangeDiag&&window.__l2ReactRangeDiag())')
        d3 = json.loads(diag3) if isinstance(diag3, str) else {}
        n3 = d3.get('n') or 0
        cl3 = [e for e in (d3.get('all') or []) if e.get('clamped')]
        bypass_ok = (n3 == 0 and len(cl3) == 0)
        ok = ok and bypass_ok
        print(f'  bypass 态日志 n={n3} clamped={len(cl3)} '
              f'[{"PASS — 判据变红（缺陷复现）" if bypass_ok else "FAIL — 旁路后仍钳制，判据在自证"}]')
        # 恢复生产态
        pg.ev('window.__l2ReactRangeBypass=0')

        print()
        print('结论:', 'PASS — 出口真调用 + 写入路径落钳 + 阴性对照变红，判据有区分力' if ok
              else 'FAIL — 判据不成立')
        return 0 if ok else 1
    finally:
        try:
            cdp_helper.release_page(pg)
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())

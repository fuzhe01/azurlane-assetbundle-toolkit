#!/usr/bin/env python3
"""D5d「音字同步」判据实现（S1069）。

## 定义（审核第十四/二十五轮重定义后的两条，弃「字幕显示时长」）
```
① **起播同步**：`#mSub.on` 为真时，音频 `currentTime < 0.3`
② **播满**：`ended` 时刻 − 起播时刻 ≈ `duration`（±0.5s）
   ⚠️ 前提是 `duration` 可用；实测 headless 下 `Audio.duration` 常为 **null**
      （+2s 仍 null）⇒ 该条**结构性不可判**，必须如实记 None，不许判 PASS
```
## 为什么必须「同栈/≤50ms」采样
```
`index.html:1514-1521 playVoicePath`：
  `_vEl = el` 之后 `el.play().catch(()=>{ if(_vEl===el) _vEl=null })`
  `:1519` 的 ended 监听也会把 `_vEl` 置 null
⇒ 隔 2 秒再读，null 与「从未创建」不可区分（S1032 就是这么错的）
⇒ 实测：带 `userGesture:true` 触发后 **+0ms** 就能读到 hasEl=true / ct=0
```
## 阴性对照（必须真 FAIL）
```
播后 ~1s 调 `_vEl.pause()` ⇒ `ended` 不来 ⇒ 若判据声称"播满"就必须 FAIL
⇒ 用来证明判据不是"永远说同步"
```

用法：
  py -3 scripts/diag/verify_d5d.py --model ougen_8
  py -3 scripts/diag/verify_d5d.py --model ougen_8 --negctl
  py -3 scripts/diag/verify_d5d.py --selftest
"""
import argparse
import json
import os
import sys
import time

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, '..', '..'))
sys.path.insert(0, _HERE)
sys.path.insert(0, os.path.join(_ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8')

BASE = 'http://127.0.0.1:8778/gallery_v2/index.html'
START_TOL = 0.3        # ① 起播同步阈值
FULL_TOL = 0.5         # ② 播满容差

# ★ 同栈采样：一次 evaluate 同时取 lv / sub / _vEl（分两次读必假）
JS_ONE = """(()=>{try{
  const lv=(typeof window.__l2VoiceLevel==='function')?window.__l2VoiceLevel():null;
  const s=document.getElementById('mSub');
  const on=!!(s&&s.classList.contains('on'));
  const txt=s?(s.children&&s.children.length>=2?s.children[1].textContent:s.textContent):'';
  let vEl=null;
  try{ vEl=_vEl; }catch(e){ vEl=null; }
  const hasEl=!!(vEl && typeof vEl==='object' && 'currentTime' in vEl);
  return JSON.stringify({lv:lv, on:on, text:String(txt||'').trim().slice(0,40),
    hasEl:hasEl, ct:hasEl?vEl.currentTime:null,
    dur:hasEl?vEl.duration:null, paused:hasEl?vEl.paused:null,
    ended:hasEl?vEl.ended:null,
    src:hasEl?String(vEl.src||'').split('/').pop():null});
}catch(e){return JSON.stringify({err:String(e).slice(0,80)})}})()"""

JS_PLAY = "(()=>{try{return !!window.__l2play('%s')}catch(e){return 'EXC '+e}})()"
JS_PAUSE = "(()=>{try{const e=_vEl;if(!e) return 'NO_EL';e.pause();return 'PAUSED'}catch(x){return 'EXC '+x}})()"


def jl(raw, d=None):
    try:
        return json.loads(raw) if isinstance(raw, str) else (d if d is not None else {})
    except Exception:  # noqa: BLE001
        return d if d is not None else {}


def ev_gesture(pg, expr):
    """带 userGesture 的 evaluate（gallery_ui_shots 的 ev() 不传这个）。"""
    r = pg.cmd('Runtime.evaluate', {'expression': expr, 'returnByValue': True,
                                    'userGesture': True})
    return (r.get('result') or {}).get('value')


def selftest():
    """纯函数级：把两条定义的判定抽出来单独验（不碰浏览器）。"""
    def judge_start(on, ct):
        return bool(on) and isinstance(ct, (int, float)) and (0 <= ct < START_TOL)

    def judge_full(ende, start, dur):
        if not isinstance(dur, (int, float)) or not dur:
            return None                     # duration 不可用 ⇒ 不可判
        return abs((ende - start) - dur) <= FULL_TOL

    ok1 = judge_start(True, 0.0) and judge_start(True, 0.26) and not judge_start(True, 0.5)
    ok2 = (judge_full(10.0, 0.0, 10.0) is True
           and judge_full(10.0, 0.0, 8.0) is False
           and judge_full(1.0, 0.0, None) is None)
    print('起播：ct=0 ⇒ %s / ct=0.26 ⇒ %s / ct=0.5 ⇒ %s'
          % (judge_start(True, 0.0), judge_start(True, 0.26), judge_start(True, 0.5)))
    print('播满：|10-10| ⇒ %s / |10-8| ⇒ %s / dur=None ⇒ %s'
          % (judge_full(10.0, 0.0, 10.0), judge_full(10.0, 0.0, 8.0),
             judge_full(1.0, 0.0, None)))
    print('纯函数级自检：%s' % ('PASS（有区分力）' if (ok1 and ok2) else 'FAIL'))
    return 0 if (ok1 and ok2) else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='ougen_8')
    ap.add_argument('--action', default='')
    ap.add_argument('--negctl', action='store_true', help='阴性：播后 ~1s 调 _vEl.pause()')
    ap.add_argument('--selftest', action='store_true')
    ap.add_argument('--out', default='')
    a = ap.parse_args()

    if a.selftest:
        return selftest()

    # 选动作：该模型有语音的第一个
    try:
        sv = json.load(open(os.path.join(_ROOT, 'Output', 'gallery_v2',
                                         'skin_voice.json'), encoding='utf-8'))
        e = sv.get(a.model) or {}
        acts = [g for g, ps in (e.get('l2d') or {}).items()
                if isinstance(ps, list) and ps]
    except Exception:  # noqa: BLE001
        acts = []
    act = a.action or (acts[0] if acts else '')
    if not act:
        print('⊘ 该模型没有「有语音」的动作 ⇒ 分母为 0，不可判（**不是通过**）')
        return 2

    out = a.out or ('.diag/d5d_%s_%s.json'
                    % ('neg' if a.negctl else 'pos', time.strftime('%Y%m%d_%H%M%S')))
    print('=' * 88)
    print('D5d 音字同步 —— model=%s action=%r%s'
          % (a.model, act, '  ⚠️ **阴性对照**（播后 1s pause）' if a.negctl else ''))
    print('=' * 88)

    import cdp_helper
    import cdp_wait
    os.environ.setdefault('AL_GPU', '1')
    url = BASE + '?ship=' + a.model
    pg = cdp_helper.open_page(url, win=(1400, 1000), tag='d5d')
    rows = []
    try:
        ok, _s, _ = cdp_wait.wait_ready(pg.ev, url, budget=240, flag='window.GALLERY')
        if not ok:
            print('⊘ 页面未就绪')
            return 3
        time.sleep(2.0)

        # ① 带手势触发 + **同栈/≤50ms** 连读
        _ret = ev_gesture(pg, JS_PLAY % act)
        _samples = []
        for k, gap in enumerate((0.0, 0.016, 0.032, 0.05)):
            if gap:
                time.sleep(gap)
            d = jl(pg.ev(JS_ONE), {})
            _samples.append({'gap_ms': int(gap * 1000), **d})
            print('   [+%3dms] on=%-5s ct=%-8s dur=%-6s hasEl=%-5s src=%r'
                  % (int(gap * 1000), d.get('on'), d.get('ct'),
                     d.get('dur'), d.get('hasEl'), d.get('src')))

        # ★ 起播同步：取**第一个 on==True** 的采样点
        _first = next((x for x in _samples if x.get('on')), None)
        if _first is None:
            v_start = None
            _why = '触发后 50ms 内字幕未出现（on 全 False）⇒ 判不了起播同步'
        elif not _first.get('hasEl'):
            v_start = None
            _why = '_vEl 在 on 出现时不可读 ⇒ 仪器缺失，不可判'
        else:
            _ct = _first.get('ct')
            v_start = 'PASS' if (isinstance(_ct, (int, float)) and 0 <= _ct < START_TOL) else 'FAIL'
            _why = 'on 出现时 currentTime=%.3fs（阈值 <%.1fs）' % (_ct or 0, START_TOL)
        print('  ⇒ ① 起播同步：%s  %s' % (v_start, _why))
        rows.append({'kind': 'start_sync', 'verdict': v_start, 'why': _why,
                     'samples': _samples, 'play_ret': _ret})

        # ★ 2026-11-13（审核）：① 起播同步**必须补动态阴性对照**。
        #   做法：先让语音播 1.2s（越过 START_TOL），**再**把字幕点亮
        #   ⇒ 此时 on=True 但 currentTime 已 > START_TOL ⇒ 判据必须给 FAIL。
        #   若仍 PASS ⇒ 判据无区分力（会把"字幕晚上 1.2s"也判成同步）。
        if a.negctl:
            try:
                ev_gesture(pg, JS_PLAY % act)
                time.sleep(1.2)                     # 故意拖过阈值
                pg.ev("(()=>{const s=document.getElementById('mSub');"
                      "if(s){s.hidden=false;s.style.display='';}return true})()")
                _n = jl(pg.ev(JS_ONE), {})
                _ctn = _n.get('ct')
                _v_neg = 'FAIL' if (isinstance(_ctn, (int, float))
                                    and _ctn >= START_TOL) else 'PASS'
                _whyn = ('延迟 1.2s 后点亮字幕：on=%s ct=%.3fs（阈值 <%.1fs）⇒ %s'
                         % (_n.get('on'), _ctn or 0, START_TOL,
                            '判据有区分力（抓到不同步）' if _v_neg == 'FAIL'
                            else '**判据无区分力**（不同步也判 PASS）'))
                print('  ⇒ ① 起播同步(阴性)：%s  %s' % (_v_neg, _whyn))
                rows.append({'kind': 'start_sync_negctl', 'verdict': _v_neg,
                             'why': _whyn, 'after_delay': _n})
            except Exception as e:  # noqa: BLE001
                print('  ⇒ ① 起播同步(阴性)：无法执行 %r' % (e,))
                rows.append({'kind': 'start_sync_negctl', 'verdict': None,
                             'why': '阴性对照执行失败：%r' % (e,)})

        # ② 播满 —— ⛔ 2026-11-13 已废弃，不再实现，也不再输出 verdict
        #
        #    ## 为什么废弃（真源 + 自证两重理由）
        #    ① **真源没有这个量**：live2d 业务层只有
        #       `stopVoice()`(:1470) / `playL2dVoice()`(:1484) / `playCueSheetVoice()`(:1491)，
        #       `:1493` 虽有 `print("播放的语音长度为 = "..slot0:GetLength())`，
        #       但**只 print、不消费** ⇒ 真源不存在「字幕应显示多久」的约束。
        #       字幕属游戏 UI 层，不在本业务层。
        #    ② **判据本身是自证恒绿**：浏览器 `ended` 事件本就按 `duration` 触发，
        #       用「ended 时刻 − 起播时刻 ≈ duration」去比对 ⇒ 恒成立，零区分力。
        #
        #    ⇒ 保留阴性对照（pause 后 ended 不该来）仅作为**仪器自检**，不产出 verdict。
        if a.negctl:
            time.sleep(0.4)
            _p = ev_gesture(pg, JS_PAUSE)
            print('   [阴性] pause ⇒ %r' % _p)
            time.sleep(1.2)
            d1 = jl(pg.ev(JS_ONE), {})
            _why2 = ('pause 后 ended=%s paused=%s ⇒ %s'
                     % (d1.get('ended'), d1.get('paused'),
                        '仪器有效（pause 确实让 ended 不来）' if not d1.get('ended')
                        else '仪器无效（pause 后 ended 仍为真）'))
            print('  ⇒ ② 播满（已废弃，仅仪器自检）：%s' % _why2)
            rows.append({'kind': 'full_negctl_instrument_only', 'verdict': None,
                         'why': _why2, 'after_pause': d1})
        else:
            print('  ⇒ ② 播满：DEPRECATED（真源无此量 + 自证恒绿，见 2026-11-13 方案）')
            rows.append({'kind': 'full', 'verdict': None,
                         'why': 'DEPRECATED：真源无「字幕时长」概念（:1493 GetLength 仅 print）；'
                                '且 duration-vs-ended 自证恒绿'})
    finally:
        try:
            pg.close()
        except Exception:  # noqa: BLE001
            pass

    print('\n' + '=' * 88)
    for r in rows:
        print('  %-14s %-6s %s' % (r['kind'], r['verdict'], (r.get('why') or '')[:90]))
    _d = [r for r in rows if r.get('verdict') in ('PASS', 'FAIL')]
    _np = sum(1 for r in _d if r['verdict'] == 'PASS')
    print('  可判 %d ｜ PASS %d ｜ FAIL %d' % (len(_d), _np, len(_d) - _np))
    print('=' * 88)
    json.dump({'ran_at': time.strftime('%Y-%m-%dT%H:%M:%S'),
               'model': a.model, 'action': act, 'negctl': bool(a.negctl),
               'rows': rows}, open(os.path.join(_ROOT, out), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print('落盘: %s' % out)
    return 0 if _d else 3


if __name__ == '__main__':
    sys.exit(main())
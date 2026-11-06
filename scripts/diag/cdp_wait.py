# -*- coding: utf-8 -*-
"""CDP 页面就绪等待——不要用 `document.readyState` 当门槛。

🔴 2026-10-27 实测踩到的假失败总根因
    headless Chrome 起来后，`/json` 里那条 tab 的 `url` 已经写着目标页，但此刻 CDP 会话
    连上的**执行上下文还是 `about:blank`**。而 `about:blank` 的 `document.readyState`
    天生就是 `'complete'` ⇒ 于是 `while readyState != 'complete': sleep()` 这种门槛
    **第一次判就放行**，后续所有 `Runtime.evaluate` 全打在空白页上，症状是：

      - `typeof openShip === 'undefined'` / `ERR openShip is not defined`
      - `document.scripts.length === 0`（页面脚本一个都没加载）
      - `Cannot read properties of undefined (reading 'internalModel')`
      - `Execution context was destroyed`（导航把旧上下文干掉）

    这些都被当成「产品坏了 / 样本不存在」记进了假绿和假红里。真实页面
    （263KB html + vendor live2d + 5 模型索引）在这台机器上要 **约 41 秒**才 `complete`。

✅ 正确的就绪判据（三件同时成立）
    1. `location.href` 真的等于目标 URL（不是 `about:blank`）
    2. `document.readyState === 'complete'`
    3. 业务标志在（默认 `window.GALLERY`）

    `Execution context was destroyed` 在导航期间属正常，重试即可，不能据此判产品故障。

用法
    from cdp_wait import wait_ready
    wait_ready(ev, 'http://127.0.0.1:8778/gallery_v2/index.html', budget=120)
"""
import time


def page_state(ev):
    """一次探针读回 (href, readyState)。读不到（上下文被销毁）返回 (None, None)。"""
    try:
        href = ev('location.href')
        if isinstance(href, str) and href.startswith('EVALERR'):
            return None, None
        return href, ev('document.readyState')
    except RuntimeError:
        return None, None


def wait_ready(ev, want_url, budget=120, flag='window.GALLERY', poll=1.0, quiet=True):
    """等到 `want_url` 真的加载完且业务标志就绪。返回 (ok, 已用秒数, 最后一次状态)。

    budget 默认 120 秒：实测本项目画廊页面 `complete` 需约 41 秒，留三倍余量。
    """
    tail = str(want_url).split('//')[-1].rstrip('/')
    t0 = time.time()
    last = (None, None, None)
    while time.time() - t0 < budget:
        href, rs = page_state(ev)
        have = None
        if href is not None and rs == 'complete':
            try:
                have = ev(flag) if flag else True
            except RuntimeError:
                have = None
        last = (href, rs, have)
        if href is not None and tail in href and rs == 'complete' and have:
            return True, round(time.time() - t0, 1), last
        time.sleep(poll)
    return False, round(time.time() - t0, 1), last


def eval_when_ready(ev, want_url, expr, budget=120, flag='window.GALLERY'):
    """等就绪后再求值，避免把脚本送进 about:blank。返回 (value, ok, 秒数)。"""
    ok, secs, _ = wait_ready(ev, want_url, budget=budget, flag=flag)
    if not ok:
        return None, False, secs
    return ev(expr), True, secs


# ----------------------------------------------------------------------------
# S395 (2026-11-07) wait_settled: wait until a parameter value is STABLE
#
# Why this exists (auditor finding, both probes failed the same way):
#   vendor sets state.currentGroup to the idle group in the SAME frame that the
#   curve is still interpolating its last frame. So "cur == idle" does NOT mean
#   "playback finished" - a single snap() right after sees a TRANSITION value
#   (observed: v=4.2167, which is a mid-point of the 0->4->8->12 curve).
#
# Two traps this helper avoids:
#   1) Two consecutive samples taken <1 frame apart land on the SAME frame,
#      so abs-diff is always 0 => FALSE stability. Must sleep >=100ms.
#   2) A value that merely equals the expected number may have been written by
#      another channel (e.g. the curve's final value). Requires an independent
#      proof that the pin path really ran => caller passes cw_key and we also
#      report the constWins delta.
#
# Returns dict: {ok, v, cur, prio, cw, cw_delta, waited_s, samples}
#   ok = cur in idle-ish group AND prio<=1 AND value stable (3 identical) AND
#        cw_delta > 0 when cw_key given
# ----------------------------------------------------------------------------
def wait_settled(ev, read_expr, max_s=20.0, settle_n=3, step_s=0.15,
                 idle_vs=None, need_cw=False):
    """Wait for a stable parameter reading. See block comment above."""
    import time as _t
    t0 = _t.time()
    prev = None
    same = 0
    cw0 = None
    last = {}
    samples = 0
    while _t.time() - t0 < max_s:
        r = ev(read_expr, 25)
        samples += 1
        d = {}
        if isinstance(r, str) and r.startswith('{'):
            try:
                import json as _j
                d = _j.loads(r)
            except Exception:
                d = {}
        last = d
        if cw0 is None:
            cw0 = d.get('cw')
        cur = str(d.get('cur') or '')
        v = d.get('v')
        prio = d.get('prio')
        in_idle = bool(cur) and (idle_vs is None or cur not in idle_vs)
        in_idle = in_idle and ('idle' in cur or 'main' in cur or 'home' in cur)
        if in_idle and (prio or 0) <= 1 and v is not None:
            if prev is not None and abs(v - prev) < 0.01:
                same += 1
                if same >= (settle_n - 1):
                    cw_delta = (d.get('cw') or 0) - (cw0 or 0)
                    ok = (cw_delta > 0) if need_cw else True
                    return {'ok': ok, 'v': v, 'cur': cur, 'prio': prio,
                            'cw': d.get('cw'), 'cw_delta': cw_delta,
                            'waited_s': round(_t.time() - t0, 2), 'samples': samples}
            else:
                same = 0
            prev = v
        _t.sleep(step_s)
    cw_delta = (last.get('cw') or 0) - (cw0 or 0)
    return {'ok': False, 'v': last.get('v'), 'cur': last.get('cur'),
            'prio': last.get('prio'), 'cw': last.get('cw'), 'cw_delta': cw_delta,
            'waited_s': round(_t.time() - t0, 2), 'samples': samples, 'timeout': True}

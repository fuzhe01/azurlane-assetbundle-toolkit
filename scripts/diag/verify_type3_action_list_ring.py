#!/usr/bin/env python3
"""WF-16 第 21 步：`type=3`（DRAG_DOWN_ACTION）的 `action_list` 判据（2026-11-13 重写）。

## 为什么重写
初版判据验的是「索引跨点击保留」，而**真源是每次按下都重置为 1**（审核打回）。
初版没能发现，是因为它只测"连续触发时索引推进"，没测"第二次按下又从第 1 格起"。

## 真源（live2ddrag.lua）
```lua
:16-18   uv0 = { Live2DPainting.DRAG_DOWN_ACTION }          -- 只含 type=3
:242-250 startDrag:
         if not _active then
             _active = true; mouseInputDownTime = Time.time; triggerActionTime = 0
             if table.contains(uv0, actionTrigger.type) then
                 actionListIndex = 1                         -- ★ 每次按下回第 1 格
             end
:990-996 slot3 = actionTrigger.time                       -- ★ 顶层 time 优先
         elseif action_list and actionListIndex>0 then
             slot3 = action_list[actionListIndex].time      -- 兜底
:1049    if slot3 <= Time.time - mouseInputDownTime and not l2dIsPlaying then
:1052        → 播当前格
:1064        mouseInputDownTime = Time.time               -- 重置计时 ⇒ 按住可连播
:1066    elseif actionTrigger.last and actionListIndex ~= 1 then  -- last 特例
:1074    else setAbleWithFlag(false)                       -- 松手不播
:1451/1484  Set/GetDragActionIndex 只对 type=6 ⇒ type=3 索引不持久化
```

## 判据（五条，全部读载荷）
```
L1 出口可用：__l2Type3HoldTest(draw, 0) 返回 {ok,idx,n}
L2 按住门槛（阴性）：heldMs=0 而当前格 time>0 ⇒ **不播**
L3 按住到位（阳性）：heldMs 充分 ⇒ 播**当前格**且 idx 推进
L4 ★关键：**第二次按下必须又从第 1 格起**（真源 :249）
            —— 这条正是初版漏掉、导致语义做成反面的那条
L5 顶层 time 优先：挑「at.time 非空 + action_list[i].time 为空」的样本，
            断言 needMs == at.time*1000（真源 :992）
             —— 初版的样本筛选 `all(isinstance(t,(int,float)))` 把这 4 行
                结构性排除了，所以永远看不见
```

## 为什么用 `__l2Type3HoldTest` 而不是模拟点击
```
2026-11-13 实测：`__L2_SCREENOF` / `__l2LocalHitAll` 给的屏幕坐标点不中判定区
（CDP 鼠标事件与 DOM PointerEvent 都试过）。那是探针层坐标缺陷。
`__l2Type3HoldTest` 驱动的是**产品自己的** `_type3DownStart` + `_type3HoldTick`，
不是另写一份实现；`played` 从产品 `say()` 输出取。
```
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, 'scripts'))

import assertkit  # noqa: E402
import cdp_helper  # noqa: E402
import paths as P  # noqa: E402

CFG = os.path.join(P.OUT, 'gallery_v2', 'ship_l2d_map.json')


def load_rows():
    return json.load(open(CFG, encoding='utf-8'))


def pick_ring_sample(cfg):
    """n>=2、各格 action/time 非空、顶层无 time（门槛来自 action_list 项）。"""
    best = None
    for m, rows in cfg.items():
        if not isinstance(rows, list):
            continue
        for r in rows:
            at = r.get('at') or {}
            if at.get('type') != 3:
                continue
            al = r.get('action_list')
            if not isinstance(al, list) or len(al) < 2:
                continue
            if not all((x or {}).get('action') for x in al):
                continue
            if not all(isinstance((x or {}).get('time'), (int, float)) for x in al):
                continue
            if isinstance(at.get('time'), (int, float)):
                continue          # 顶层有 time 的留给 L5 专用样本
            if not r.get('draw'):
                continue
            key = (-len(al), m)
            if best is None or key < best[0]:
                best = (key, {'model': m, 'draw': r['draw'], 'n': len(al),
                              'acts': [(x or {}).get('action') for x in al],
                              'times': [(x or {}).get('time') for x in al],
                              'at_time': at.get('time')})
    return best[1] if best else None


def pick_toptime_sample(cfg):
    """顶层 at.time 非空、且 action_list[i].time 全为空（真源 :992 优先级）。"""
    for m, rows in cfg.items():
        if not isinstance(rows, list):
            continue
        for r in rows:
            at = r.get('at') or {}
            if at.get('type') != 3:
                continue
            if not isinstance(at.get('time'), (int, float)) or at['time'] <= 0:
                continue
            al = r.get('action_list')
            if not isinstance(al, list) or not al:
                continue
            if any(isinstance((x or {}).get('time'), (int, float)) for x in al):
                continue
            if not r.get('draw'):
                continue
            return {'model': m, 'draw': r['draw'], 'n': len(al),
                    'acts': [(x or {}).get('action') for x in al],
                    'times': [(x or {}).get('time') for x in al],
                    'at_time': at['time']}
    return None


HOLD = r"""(()=>{try{
  const f=window.__l2Type3HoldTest;
  if(typeof f!=='function') return JSON.stringify({missing:true});
  return JSON.stringify(f(%r, %r)||{});
}catch(e){return JSON.stringify({exc:String(e).slice(0,120)})}})()"""


def open_page(model, tag):
    pg = cdp_helper.open_page('http://127.0.0.1:8778/gallery_v2/index.html?ship=' + model,
                              win=(1400, 1000), tag=tag)
    for _ in range(20):
        time.sleep(2)
        if pg.ev("(()=>{try{return !!(window.__l2CoreRef&&window.__l2CoreRef())}"
                 "catch(e){return 0}})()") is True:
            break
    time.sleep(1.5)
    return pg


CUR = """(()=>{try{
  const m=window.__l2ModelRef&&window.__l2ModelRef();
  const mgr=m&&m.internalModel&&m.internalModel.motionManager;
  return String((mgr&&mgr.state&&mgr.state.currentGroup)||'');
}catch(e){return ''}})()"""


def to_idle(pg, limit_s=8.0):
    """真正等到离开非待机动作（真源 `_active` 之外才算空闲）。

    ## 为什么不能固定 sleep
    上一次播的动作时长可能 > 1.2s，`play('idle')` 不会立刻改写 currentGroup
    ⇒ `_type3HoldTick` 的 `isPlayingNonIdle(cg)` 会**正确**拦住
    ⇒ 判据假红（产品行为是对的，是探针没等够）。
    """
    pg.ev("(()=>{try{return !!window.__l2play('idle')}catch(e){return 0}})()")
    t0 = time.time()
    while time.time() - t0 < limit_s:
        cg = str(pg.ev(CUR) or '')
        # ★ 空串不能算空闲（实测：CUR 取不到时返回 ''，`not cg` 为真 ⇒ 立刻返回 ⇒ 没真等）
        if cg and cg.lower().startswith('idle'):
            return True
        time.sleep(0.4)
    print('    ⚠️ to_idle 超时：currentGroup 仍为 %r' % cg)
    return False


def main():
    a = assertkit.Assert('type=3 action_list（按下重置 + 按住连播）')
    cfg = load_rows()
    S = pick_ring_sample(cfg)
    if not S:
        a.check('能挑到 type=3 且 n>=2、各格 action/time 齐全的样本', {'found': None}, ok=False)
        return a.finish()
    print('环样本: %s / %s  n=%d acts=%s times=%s at.time=%s'
          % (S['model'], S['draw'], S['n'], S['acts'], S['times'], S['at_time']))

    pg = open_page(S['model'], 'g3r')
    try:
        d1 = json.loads(pg.ev(HOLD % (S['draw'], 0)) or '{}')
        ok1 = (d1.get('ok') is True and isinstance(d1.get('n'), int)
               and d1['n'] == S['n'])
        a.check('L1 出口 __l2Type3HoldTest(%s,0) 必须返回 ok/n（n==%d）'
                % (S['draw'], S['n']), d1, ok=ok1)
        if not ok1:
            return a.finish()

        need0 = (S['at_time'] if isinstance(S['at_time'], (int, float))
                 else S['times'][0]) * 1000.0
        print('  当前格门槛 needMs=%.0f' % need0)

        # ── L2 阴性：heldMs=0 < need ⇒ 不播 ──────────────────────
        to_idle(pg)
        d2 = json.loads(pg.ev(HOLD % (S['draw'], 0)) or '{}')
        a.check('L2 阴性：heldMs=0 < 需要 %.0fms ⇒ 不播（played 为 null）' % need0,
                d2, ok=(d2.get('played') is None))

        # ── L3 阳性：heldMs 充分 ⇒ 播当前格且 idx 推进 ───────────
        to_idle(pg)
        hold = int(need0) + 400
        d3 = json.loads(pg.ev(HOLD % (S['draw'], hold)) or '{}')
        want3 = S['acts'][0]
        played3 = str(d3.get('played') or '')
        a.check('L3 阳性：heldMs=%d >= 需要 %.0fms ⇒ 播第 1 格 %r 且 idx→1'
                % (hold, need0, want3),
                {'res': d3, 'want': want3},
                ok=(want3 in played3 and d3.get('idx') == 1))

        # ── L4 ★关键：第二次按下必须又从第 1 格起 ────────────────
        to_idle(pg)
        d4 = json.loads(pg.ev(HOLD % (S['draw'], hold)) or '{}')
        played4 = str(d4.get('played') or '')
        a.check('L4 ★ 第二次按下必须**又从第 1 格起**播 %r（真源 :249 按下重置索引）'
                '—— 若播成第 2 格，说明做成了"跨点击保留"（初版的错）'
                % want3,
                {'res': d4, 'want': want3, 'acts': S['acts']},
                ok=(want3 in played4 and d4.get('idx') == 1))

        # ── L5 顶层 time 优先 ─────────────────────────────────────
        T = pick_toptime_sample(cfg)
        if not T:
            a.check('L5 能挑到「at.time 非空 + action_list[i].time 全空」的样本',
                    {'found': None}, ok=False)
        else:
            print('顶层time样本: %s / %s at.time=%s times=%s'
                  % (T['model'], T['draw'], T['at_time'], T['times']))
            pg2 = open_page(T['model'], 'g3t')
            try:
                d5 = json.loads(pg2.ev(HOLD % (T['draw'], 0)) or '{}')
                want_need = float(T['at_time']) * 1000.0
                a.check('L5 顶层 time 优先：needMs 必须 == at.time*1000 = %.0f'
                        '（真源 :992-996；若为 0 说明只读了 action_list[i].time）'
                        % want_need,
                        {'res': d5, 'wantNeedMs': want_need},
                        ok=(isinstance(d5.get('needMs'), (int, float))
                            and abs(d5['needMs'] - want_need) < 1e-6))
            finally:
                try:
                    pg2.close()
                except Exception:
                    pass
    finally:
        try:
            pg.close()
        except Exception:
            pass
    return a.finish()


if __name__ == '__main__':
    sys.exit(0 if main() is True else 1)

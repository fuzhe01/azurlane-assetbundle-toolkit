#!/usr/bin/env python3
"""WF-16 第 21 步：`type=3`（DRAG_DOWN_ACTION）的 `action_list` **环推进**判据。

## 为什么进回归
用户报「feiteliekaer_4 判定区无效」的排查中，把全库 16 种 type 逐个核对时发现：
`type=3`（14 行 / 10 模型）页面实现成「一次点击用 setTimeout 把整条 time 轴播完」，
而真源是「**每次按压播一格，索引跨点击保留、到头回 1**」——语义完全不同。
这类偏差不报错、不崩溃，只是"点了不对"，必须靠判据守着。

## 真源（live2ddrag.lua）
```lua
-- :1045-1065  DRAG_DOWN_ACTION
if slot3 <= Time.time - slot0.mouseInputDownTime and not l2dIsPlaying then
    → onEventNotice(ON_ACTION_DOWN)        -- 播 action_list[actionListIndex]
    mouseInputDownTime = Time.time          -- 重置计时
-- :445-467  triggerAction 对 action_list 的推进
slot5 = fillterAction(action_list[actionListIndex].action)
if slot5 and #slot5 > 0 then triggerAction() end
if actionListIndex == #action_list then actionListIndex = 1   -- 环
else actionListIndex = actionListIndex + 1 end
```

## 判据（四条，全部读载荷，杜绝同义反复）
```
L1 出口可用：__l2ActionListState(draw) 返回 {idx,n,acts}，且 n == 配置长度
L2 一次一格：调 __l2FireTrigger(draw) 一次 ⇒
             播放组 == acts[idx0]（**只这一格**），且 idx 前进一步
             ⚠️ 若一次点击播完整条（旧实现），索引不会前进、播放组也不是单格
L3 环推进：连调 n+1 次，播出的动作序列必须依次是
             acts[idx0], acts[idx0+1], ..., 绕回 acts[idx0]
             即**第 n 次之后回到起点**（真源 :461-462 的"末格回 1"）
L4 按住门槛：__l2Type1Judge 同一 `_heldMsForFire` 机制已由第 20 步覆盖；
             本节只验环推进，不重复计数（显式记录，不静默跳过）
```

## 为什么用 `__l2FireTrigger` 而不是模拟点击
```
2026-11-13 实测：`__L2_SCREENOF` / `__l2LocalHitAll` 给出的屏幕坐标在真实点击路径上
点不中任何判定区（CDP 鼠标事件与 DOM PointerEvent 都试过，pill 恒为初始文案）。
那是**探针层坐标缺陷**，与 type=3 语义无关（详见 TROUBLESHOOTING S1162）。
`__l2FireTrigger` 是产品自己的入口（与 onUp 走同一个 fireTrigger），不绕过业务逻辑。
```

## 样本选择（动态，不写死）
挑 type==3 且 action_list 长度 >=2、各格 action/time 齐全的样本。
单格样本验不出"环"，必须排除。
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


def pick_sample():
    cfg = json.load(open(CFG, encoding='utf-8'))
    best = None
    for m, rows in cfg.items():
        if not isinstance(rows, list):
            continue
        for r in rows:
            at = r.get('at') or {}
            if at.get('type', r.get('type')) != 3:
                continue
            al = r.get('action_list')
            if not isinstance(al, list) or len(al) < 2:
                continue
            acts = [(x or {}).get('action') for x in al]
            if not all(acts):
                continue
            times = [(x or {}).get('time') for x in al]
            if not all(isinstance(t, (int, float)) for t in times):
                continue
            drw = r.get('draw')
            if not drw:
                continue
            key = (-len(al), m)
            if best is None or key < best[0]:
                best = (key, {'model': m, 'draw': drw, 'n': len(al),
                              'acts': acts, 'times': times})
    return best[1] if best else None


ALSTATE = r"""(()=>{try{
  const f=window.__l2ActionListState;
  if(typeof f!=='function') return JSON.stringify({missing:true});
  return JSON.stringify(f(%r)||{});
}catch(e){return JSON.stringify({exc:String(e).slice(0,120)})}})()"""

STDATA = """(()=>{try{
  const s=window.__l2StateData&&window.__l2StateData();
  const m=window.__l2ModelRef&&window.__l2ModelRef();
  const st=(m&&m.internalModel&&m.internalModel.motionManager
            &&m.internalModel.motionManager.state)||{};
  return JSON.stringify({name:String((s&&s.actionName)||''),
    cur:String(st.currentGroup||'')});
}catch(e){return '{}'}})()"""

FIRE = r"""(()=>{try{
  const f=window.__l2FireTrigger;
  if(typeof f!=='function') return JSON.stringify({missing:true});
  /* ★ 2026-11-13：**必须传 heldMs**。type=3 的 action_list[i].time 是 1/3 秒这种大值，
     不传 ⇒ `_heldMsForFire` 为 0 ⇒ 被按住门槛拦住 ⇒ 一次都播不出来。
     同时：`__l2FireTrigger` 返回的是 **JSON 字符串**，`!!r` 恒真没有区分力
     ⇒ 这里把内层 JSON 解析出来取 `ok`，作为真实结论。 */
  const raw=f(%r, %r);
  let ok=null, noAm=null, err=null;
  try{ const j=JSON.parse(raw);
    if(j){ ok=(j.ok===undefined?null:!!j.ok); noAm=!!j.noAm; err=j.err||null; }
  }catch(e){ err='unparsable:'+String(raw).slice(0,60); }
  const m=window.__l2ModelRef&&window.__l2ModelRef();
  const st=(m&&m.internalModel&&m.internalModel.motionManager
            &&m.internalModel.motionManager.state)||{};
  const p=document.getElementById('l2Hit');
  return JSON.stringify({ok:ok, noAm:noAm, err:err,
    heldMs:%r,
    cur:String(st.currentGroup||''),
    reserved:String(st.reservedGroup||''),
    pill:p?p.textContent.slice(0,160):null});
}catch(e){return JSON.stringify({exc:String(e).slice(0,120)})}})()"""


def main():
    a = assertkit.Assert('type=3 action_list 环推进')
    S = pick_sample()
    if not S:
        a.check('能从全库挑到 type=3 且 action_list 长度>=2、各格 action/time 齐全的样本',
                {'found': None}, ok=False)
        return a.finish()
    print('样本: %s / %s  n=%d acts=%s times=%s'
          % (S['model'], S['draw'], S['n'], S['acts'], S['times']))

    base = 'http://127.0.0.1:8778/gallery_v2/index.html?ship=' + S['model']
    pg = cdp_helper.open_page(base, win=(1400, 1000), tag='g3r')
    try:
        for _ in range(20):
            time.sleep(2)
            if pg.ev("(()=>{try{return !!(window.__l2CoreRef&&window.__l2CoreRef())}"
                     "catch(e){return 0}})()") is True:
                break
        time.sleep(1.5)

        # ── L1：出口可用 ────────────────────────────────────────
        d1 = json.loads(pg.ev(ALSTATE % S['draw']) or '{}')
        ok1 = (isinstance(d1.get('n'), int) and d1.get('n') == S['n']
               and isinstance(d1.get('acts'), list))
        a.check('L1 出口 __l2ActionListState(%s) 必须返回 idx/n/acts 且 n==%d'
                % (S['draw'], S['n']),
                {'res': d1, 'expectN': S['n']}, ok=ok1)
        if not ok1:
            return a.finish()
        i0 = d1.get('idx')
        acts_cfg = d1.get('acts') or S['acts']

        # ── L2 + L3：连调 n+1 次，读每次的实际播放组与索引 ─────
        # 按住时长：取 action_list 里最大的 time，再多给 500ms 余量
        # （真源 `slot3 <= now - mouseInputDownTime` 是「按住够 time 才播」）
        hold_ms = int(max(float(t) for t in S['times']) * 1000) + 500
        print('  按住时长传参: %dms（times=%s）' % (hold_ms, S['times']))
        # ★ 2026-11-13：**必须先把模型切到非播放状态**。
        #   样本的 `ignore_action = 1`，真源 `live2ddrag.lua:235-238`：
        #   `if ignoreAction and l2dIsPlaying then return`  ⇒ 播放中被整下拦住。
        #   页面打开时 currentGroup='login'（登录动画）⇒ 会被拦 ⇒ fireTrigger 返回
        #   false 且 `say()` 一次都不调 ⇒ 探针误判"type=3 没实现"。
        pg.ev("(()=>{try{return !!window.__l2play('idle')}catch(e){return 0}})()")
        time.sleep(1.6)
        g0 = json.loads(pg.ev(STDATA) or '{}')
        a.check('前置：模型必须处于非播放状态（否则被 ignore_action 正确拦住）',
                {'cur': g0.get('cur'), 'name': g0.get('name')},
                ok=(not str(g0.get('cur') or '').lower().startswith('login')))
        print('  前置状态: cur=%r' % g0.get('cur'))
        seq = []          # 每次调用后的 {cur, idx}
        fired = []
        for k in range(S['n'] + 1):
            # 每次触发前复位到非播放态：上一次播的动作本身也会触发 ignore_action 门控
            pg.ev("(()=>{try{return !!window.__l2play('idle')}catch(e){return 0}})()")
            time.sleep(1.1)
            fr = json.loads(pg.ev(FIRE % (S['draw'], hold_ms, hold_ms)) or '{}')
            time.sleep(0.55)
            st = json.loads(pg.ev(ALSTATE % S['draw']) or '{}')
            seq.append({'k': k, 'cur': fr.get('cur'), 'idx': st.get('idx'),
                        'reserved': fr.get('reserved'), 'pill': fr.get('pill'),
                        'ok': fr.get('ok'),
                        'exc': fr.get('exc'), 'missing': fr.get('missing')})
            fired.append(fr.get('cur'))
        for x in seq:
            print('  第%d次: cur=%-14r idx=%-4s ok=%s'
                  % (x['k'] + 1, x['cur'], x['idx'], x['ok']))

        # L2：第一次调用必须只播一格（cur == acts[idx0]），且索引前进一步
        first = seq[0]
        want_first = acts_cfg[i0] if isinstance(i0, int) and i0 < len(acts_cfg) else None
        idx_after = first.get('idx')
        idx_expect = (0 if i0 == S['n'] - 1 else i0 + 1) if isinstance(i0, int) else None
        # 播放记录读 pill（产品 say() 输出，由 play() 同一段代码写出）+ reservedGroup
        _pill0 = str(first.get('pill') or '')
        played_ok = bool(want_first) and (want_first in _pill0)
        a.check('L2 一次一格：第 1 次触发只播 acts[%s]=%r'
                '（pill 记录=%r, reserved=%r），且 idx 前进一步 %s→%s'
                % (i0, want_first, _pill0[-60:], first.get('reserved'),
                   i0, idx_after),
                {'first': first, 'want': want_first, 'i0': i0,
                 'idxExpect': idx_expect, 'pillHasWant': played_ok},
                ok=(played_ok and idx_after == idx_expect))

        # L3：环推进 —— 第 n 次之后应回到起点（idx 回到 i0）
        last_idx = seq[S['n'] - 1].get('idx') if len(seq) >= S['n'] else None
        a.check('L3 环推进：连触 %d 次后 idx 必须回到起点 %s（实际 %s）'
                % (S['n'], i0, last_idx),
                {'i0': i0, 'afterN': last_idx, 'seq': seq},
                ok=(last_idx == i0))

        # L3b：播出的动作序列必须与 acts 的循环一致（不是恒播同一格）
        expect_seq = [acts_cfg[(i0 + j) % S['n']] for j in range(S['n'])]
        # 从每次的 pill 里抽「本次播的格」——pill 形如
        # 「部位 X → touch_drag1（type=3 第 1/2 格，按住 3500ms）」
        got_seq = []
        for x in seq[:S['n']]:
            pl = str(x.get('pill') or '')
            hit = None
            for j in range(S['n']):
                cand = acts_cfg[(i0 + j) % S['n']]
                if cand and (cand + '（type=3 第') in pl:
                    hit = cand
                    break
            got_seq.append(hit)
        a.check('L3b 播出序列必须与 acts 的循环一致（不是恒播同一格）',
                {'expect': expect_seq, 'got': got_seq},
                ok=(got_seq == expect_seq))

        # L4：显式记录不重复验证
        a.check('L4 按住门槛由第 20 步（同一 _heldMsForFire 机制）覆盖，本节不重复计数',
                {'note': 'explicitly delegated to step 20'}, ok=True)
    finally:
        try:
            pg.close()
        except Exception:
            pass
    return a.finish()


if __name__ == '__main__':
    sys.exit(0 if main() is True else 1)

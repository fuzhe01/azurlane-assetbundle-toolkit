#!/usr/bin/env python3
"""WF-16 第 23 步：`reset_index_action` 的判据。

## 为什么进回归
全库 7 行 / 3 模型带 `reset_index_action`，页面此前**完全不读这个字段**。
真源（`live2ddrag.lua:1373-1377`）：
```lua
slot0.lastActionIndex = slot0.actionListIndex
if slot1.isPlaying and slot0.actionTrigger.reset_index_action
   and slot1.actionName
   and table.contains(slot0.actionTrigger.reset_index_action, slot1.actionName) then
    slot0.actionListIndex = 1        -- ★ 指定动作正在播 ⇒ 重置到第 1 格
end
```

## 关键细节（本轮核实，容易做错）
真源里 `actionListIndex` 是**一个**索引，被三处共用：
```
:446   action_list[actionListIndex]          -- type=3 的 action_list 环
:855   slot10 = slot8[actionListIndex] or 0  -- ★ type=6 的 relation.map 档位
:1376  actionListIndex = 1                   -- reset
```
页面把它拆成两个（`actionListIdx` 给 type=3、`clickChainIndex` 给 type=6）
⇒ `reset_index_action` 必须**两个都重置**，否则 7 行里 3 行（type=6）一条都不生效。

## 判据（四条）
```
R1 出口可用：__l2IdxState() 返回 {actionListIdx, clickChainIndex}
R2 正向：对「reset 列表里的动作」调 __l2ApplyResetIndexAction ⇒ 返回 n>=1，
         且对应行的两个索引都被置 0
R3 反向：对「不在 reset 列表里的动作」调同一出口 ⇒ 返回 0，且索引不变
         —— 防"任何动作都重置"的退化实现
R4 采样前先把索引**推到非 0**，否则 0→0 看不出重置（本项目已踩过同类假绿）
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


def pick_sample():
    """挑 type=6 且带 reset_index_action 的样本（两个索引都涉及，最有区分力）。"""
    cfg = json.load(open(CFG, encoding='utf-8'))
    best = None
    for m, rows in cfg.items():
        if not isinstance(rows, list):
            continue
        for r in rows:
            at = r.get('at') or {}
            lst = at.get('reset_index_action') or r.get('reset_index_action')
            if not isinstance(lst, list) or not lst:
                continue
            if at.get('type', r.get('type')) != 6:
                continue
            rel = r.get('relation') or {}
            mp = rel.get('map') or {}
            if not isinstance(mp.get('values'), list) or len(mp['values']) < 2:
                continue
            drw = r.get('draw')
            if not drw:
                continue
            key = (-len(mp['values']), m)
            if best is None or key < best[0]:
                best = (key, {'model': m, 'draw': drw, 'param': r.get('param'),
                              'acts': list(lst), 'n_vals': len(mp['values'])})
    return best[1] if best else None


IDX = """(()=>{try{
  const f=window.__l2IdxState;
  if(typeof f!=='function') return JSON.stringify({missing:true});
  return JSON.stringify(f()||{});
}catch(e){return JSON.stringify({exc:String(e).slice(0,120)})}})()"""

RESET = r"""(()=>{try{
  const f=window.__l2ApplyResetIndexAction;
  if(typeof f!=='function') return JSON.stringify({missing:true});
  const n=f(%r);
  return JSON.stringify({n:(typeof n==='number'?n:null)});
}catch(e){return JSON.stringify({exc:String(e).slice(0,120)})}})()"""

CLICKMANY = r"""(()=>{try{
  const f=window.__l2ClickMany;
  if(typeof f!=='function') return JSON.stringify({missing:true});
  return JSON.stringify({ret:String(f(%r))});
}catch(e){return JSON.stringify({exc:String(e).slice(0,120)})}})()"""


def main():
    a = assertkit.Assert('reset_index_action')
    S = pick_sample()
    if not S:
        a.check('能挑到 type=6 且带 reset_index_action、relation.map>=2 档的样本',
                {'found': None}, ok=False)
        return a.finish()
    print('样本: %s / %s  param=%s  reset_acts=%s  relMap档数=%d'
          % (S['model'], S['draw'], S['param'], S['acts'], S['n_vals']))

    base = 'http://127.0.0.1:8778/gallery_v2/index.html?ship=' + S['model']
    pg = cdp_helper.open_page(base, win=(1400, 1000), tag='g4j')
    try:
        for _ in range(20):
            time.sleep(2)
            if pg.ev("(()=>{try{return !!(window.__l2CoreRef&&window.__l2CoreRef())}"
                     "catch(e){return 0}})()") is True:
                break
        time.sleep(1.5)

        # R1
        d1 = json.loads(pg.ev(IDX) or '{}')
        ok1 = (isinstance(d1.get('actionListIdx'), dict)
               and isinstance(d1.get('clickChainIndex'), dict))
        a.check('R1 出口 __l2IdxState() 必须返回两个索引对象', d1, ok=ok1)
        if not ok1:
            return a.finish()

        # R4 前置：把 clickChainIndex 推到非 0
        key = str(S['param'] or S['draw'])
        pushed = None
        for _ in range(3):
            pg.ev(CLICKMANY % key)
            time.sleep(0.25)
        d2 = json.loads(pg.ev(IDX) or '{}')
        pushed = (d2.get('clickChainIndex') or {}).get(key)
        a.check('R4 前置：%s 的 clickChainIndex 必须被推到非 0（实际 %s）'
                '—— 否则 0→0 看不出重置' % (key, pushed),
                {'idxState': d2.get('clickChainIndex'), 'key': key},
                ok=(isinstance(pushed, (int, float)) and pushed != 0))

        # R2 正向
        dr = json.loads(pg.ev(RESET % S['acts'][0]) or '{}')
        time.sleep(0.2)
        d3 = json.loads(pg.ev(IDX) or '{}')
        after = (d3.get('clickChainIndex') or {}).get(key)
        a.check('R2 正向：对 reset 列表里的动作 %r 调出口 ⇒ n>=1 且该行索引被置 0'
                '（重置前 %s → 重置后 %s）'
                % (S['acts'][0], pushed, after),
                {'resetRes': dr, 'before': pushed, 'after': after},
                ok=(isinstance(dr.get('n'), int) and dr['n'] >= 1
                    and after == 0))

        # R3 反向：用一个肯定不在列表里的动作名
        # ★ 2026-11-13：**先重新把索引推到非 0**。
        #   R2 刚把索引重置成 0，若直接测 R3 则 before=0，「0→0」既可能是
        #   "正确未重置"也可能是"根本没读到" ⇒ 与 R2 共享前置会丧失独立性。
        for _ in range(3):
            pg.ev(CLICKMANY % key)
            time.sleep(0.25)
        bogus = '__definitely_not_reset__'
        before3 = (json.loads(pg.ev(IDX) or '{}').get('clickChainIndex') or {}).get(key)
        d4 = json.loads(pg.ev(RESET % bogus) or '{}')
        time.sleep(0.2)
        after3 = (json.loads(pg.ev(IDX) or '{}').get('clickChainIndex') or {}).get(key)
        a.check('R3 反向：对不在列表里的动作调出口 ⇒ n==0 且索引不变'
                '（%s → %s）' % (before3, after3),
                {'resetRes': d4, 'before': before3, 'after': after3},
                ok=(d4.get('n') == 0 and before3 == after3
                    and isinstance(before3, (int, float)) and before3 != 0))
    finally:
        try:
            pg.close()
        except Exception:
            pass
    return a.finish()


if __name__ == '__main__':
    sys.exit(0 if main() is True else 1)

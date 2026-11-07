#!/usr/bin/env python3
"""S569 修 eval 的 state_set：同一行的多个触发组必须**按序连做**，不能用归零基线。

## 根本矛盾
```
eval 现在的做法：
  ① goto_idle（把参数归 0）⇒ baseline=0
  ② 播一个触发组 → 观测
⇒ 问题：真源的相对语义是 `parameterTargetValue + delta`
        而 parameterTargetValue 是**上一条动作留下的值**
        （游戏中用户先点了 A，再点 B，B 用的是 A 之后的目标值）

实测证据（verify_change_exec）：
  beilaosenlin_2/dxbz4  change=[[1,[touch_drag3],+1], [1,[touch_idle18],-1]]
  · touch_drag3（先） ⇒ v 0→1，got=1     ✅
  · touch_idle18（后）⇒ v 1→0，got=0     ✅  ← **依赖 touch_drag3 刚写的 1**
  而 eval 每条都先归 0 ⇒ touch_idle18 的 baseline=0 ⇒ want=abs(0-1)=1
     ⇒ 产品给 0 ⇒ FAIL（**但产品是对的**）
```

## 修法（在 eval 侧）
```
同一 source_row_id 的多条 state_set：
  · 第一条：goto_idle 后播（baseline 由真源 start_value 或当前值决定）
  · 后续条：**不归零**，直接把上一条的结果作为 baseline
⇒ 这样才符合真源「连续操作」的语义
⇒ 且必须记录 baseline 来源（是 start 还是上一条的 after）
```

## 实现
```
在 run_state_set 里加参数 carry（上一条的 after），
若 carry 存在 ⇒ 不 goto_idle，直接用它做 baseline
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\eval_behavior_spec.py'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S569' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')

    # ① run_state_set 增加 carry 支持
    OLD = """def run_state_set(ob, sp, idle_set, state_wait='natural', max_wait=30.0):
    i, e = sp['input'], sp['expect']
    gtrig, pid = i['trigger_group'], i['param']
    # S409c navigate to THIS spec's model first (multi-model spec file covers 137 models)
    nav_to_model(ob, getattr(ob, "base_url", DEFAULT_URL), sp.get("model") or "")
    ok, g = goto_idle(ob, idle_set)
    if not ok:
        return dict(verdict='ERROR', why='进不了待机态（currentGroup=%r）' % g,
                    decisive=False, observed={})
    baseline = ob.param(pid)
    if baseline is None:
        return dict(verdict='ERROR', why='触发前读不到参数 %s' % pid, decisive=False, observed={})"""
    NEW = """def run_state_set(ob, sp, idle_set, state_wait='natural', max_wait=30.0,
                   carry=None):
    \"\"\"S569 `carry` = 同一行上一条触发组的 after 值（真源「连续操作」语义）。

    ## 为什么需要 carry（决定性实测）
    ```
    真源的相对语义是 `parameterTargetValue + delta`，而 parameterTargetValue
    是**上一条动作留下的目标值**（游戏中用户先点 A 再点 B）。
    而 eval 每条都 goto_idle 归 0 ⇒ baseline 恒 0 ⇒ 期望算错。

    实测 beilaosenlin_2/dxbz4 change=[[touch_drag3,+1],[touch_idle18,-1]]：
      touch_drag3  v 0→1  got=1  ✅
      touch_idle18 v 1→0  got=0  ✅  ← **依赖上一条刚写的 1**
      而 eval 归零后 want=abs(0-1)=1 ⇒ 报 FAIL，**但产品是对的**
    ```
    ⇒ 同一 source_row 的后续触发组必须**沿用上一条的 after 作为 baseline**
    \"\"\"
    i, e = sp['input'], sp['expect']
    gtrig, pid = i['trigger_group'], i['param']
    nav_to_model(ob, getattr(ob, "base_url", DEFAULT_URL), sp.get("model") or "")
    if carry is None:
        ok, g = goto_idle(ob, idle_set)
        if not ok:
            return dict(verdict='ERROR', why='进不了待机态（currentGroup=%r）' % g,
                        decisive=False, observed={})
        baseline = ob.param(pid)
        base_src = 'idle'
    else:
        baseline = carry
        base_src = 'carry'
    if baseline is None:
        return dict(verdict='ERROR', why='触发前读不到参数 %s' % pid, decisive=False, observed={})"""

    if OLD not in t:
        print('FAIL: run_state_set anchor not found')
        return 1
    t = t.replace(OLD, NEW, 1)

    # ② observed 里带 base_src
    OLD2 = """    return dict(verdict=v, why=why, decisive=dec,
                observed={'baseline': baseline, 'after': after, 'want': exp,
                          'play_ret': pr, 'started_group': g2,
                          'op_kind': e.get('op_kind')})"""
    NEW2 = """    return dict(verdict=v, why=why, decisive=dec,
                observed={'baseline': baseline, 'after': after, 'want': exp,
                          'play_ret': pr, 'started_group': g2,
                          'op_kind': e.get('op_kind'),
                          'base_src': base_src})"""
    if OLD2 in t:
        t = t.replace(OLD2, NEW2, 1)
    else:
        print('WARN: observed 锚点未找到')

    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
#!/usr/bin/env python3
"""§350 让 `state_set_by_group` **优先用真源 `state_sets`**，不再只用曲线末值。

## 缺陷（本轮最后一层）
```
build_state_map 的循环：
  for p in action:
      c = curves.get(p)
      if c and abs(c['end']) > 0.5:        ← 只用**曲线末值**
          values[p] = round(c['end'], 4)

实测 lafeiii_3 / touch_drag3 / touch_drag1：
  真源 state_sets: **1**
  曲线末值（motion3.json）: **0**
  ⇒ state_set_by_group 里没有它 ⇒ 前端 captureActionState 钉不进去 ⇒ pin 表空
```

**⇒ 真源 `listener_data.change` 与「曲线末值」是**两份不同的数据**：
   前者是游戏**显式**的状态转移；后者是动画曲线的终点。
   它们可以不一致（动画没画到位、但有状态意图）。**

## 修法（真源优先，曲线兜底）
```
by_group[g] = 先放真源 state_sets[g] 里的值
             再用曲线末值**补充**真源没表态的参数
⇒ 与前端 L2406 注释的既定策略一致：「真源优先，推断兜底」
```

## 判据
```
① ougen_8 的两条必须**不变**（touch_idle11/touch_idle12，与旧值一致）
② lafeiii_3 从 **0 条** 变成 > 0 条
③ 全库总数从 125 条显著上升
④ 自测：lafeiii_3/touch_drag3 必须含 touch_drag1=1（真源值，不是曲线的 0）
```
"""
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
SCRIPT = ROOT + r'\scripts\build_motion_chain_map.py'

OLD = '''    by_group = {}
    for group, curves in full_by_group.items():
        values = {}
        for p in action:
            c = curves.get(p)
            if c and abs(c['end']) > 0.5:
                values[p] = round(c['end'], 4)
        if values:
            by_group[group] = values
    return params, by_group'''

NEW = '''    by_group = {}
    # 🔴 2026-11-06（§350）**真源优先，曲线兜底**
    #    ## 缺陷（本轮最后一层）
    #    ```
    #    原实现只用「曲线末值」（abs(c['end'])>0.5）
    #    实测 lafeiii_3/touch_drag3/touch_drag1：
    #      真源 state_sets = **1**；曲线末值 = **0**
    #    ⇒ state_set_by_group 里没有它 ⇒ 前端 captureActionState 钉不进去 ⇒ pin 表空
    #    ⇒ 那个模型的 const 档永远验不了
    #    ```
    #    ## 两份数据的本质差异
    #    ```
    #    `listener_data.change` = 游戏**显式**的状态转移意图（权威）
    #    `曲线末值`             = 动画曲线的终点（推断）
    #    ⇒ 它们可以不一致（动画没画到位、但有状态意图）
    #    ⇒ 与前端 L2406 既定策略一致：「真源优先，推断兜底」
    #    ```
    true_ss, _rel = build_true_state_sets(model)
    for group, curves in full_by_group.items():
        values = {}
        # ① 真源优先：`change` 里明确表态的（含 0 ⇒ 显式擦除也是状态）
        for p, v in (true_ss.get(group) or {}).items():
            try:
                values[p] = round(float(v), 4)
            except Exception:
                pass
        # ② 曲线兜底：真源没表态的参数，用曲线末值（只收非零，避免把"普通 0 填充"当关闭）
        for p in action:
            if p in values:
                continue
            c = curves.get(p)
            if c and abs(c['end']) > 0.5:
                values[p] = round(c['end'], 4)
        if values:
            by_group[group] = values
    return params, by_group'''


def md5(p):
    import hashlib
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(SCRIPT)
    text = io.open(SCRIPT, encoding='utf-8', newline='').read()
    if '真源优先，曲线兜底**\n    #    ## 缺陷' in text or 'true_ss, _rel = build_true_state_sets(model)' in text:
        print('⊘ 已改')
        return 0
    if OLD not in text:
        print('✗ 锚点不存在')
        return 1
    text = text.replace(OLD, NEW, 1)
    if md5(SCRIPT) != before:
        print('✗ 写前变了')
        return 2
    io.open(SCRIPT, 'w', encoding='utf-8', newline='').write(text)
    print(f'✅ 已改  md5 {before} → {md5(SCRIPT)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
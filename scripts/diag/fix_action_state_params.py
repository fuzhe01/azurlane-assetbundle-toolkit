#!/usr/bin/env python3
"""§349 把硬编码的 `ACTION_STATE_PARAMS` 改成**从真源数据推导的规则**。

## 缺陷（本轮追到底的最后一个硬编码）
```
build_motion_chain_map.py 里：
  ACTION_STATE_PARAMS = {'ougen_8': {'KissShow','BoobHeart','ButtHeart1','ButtHeart2'}}
  ↑ **手写硬编码，全库只有这 1 个模型**

而 build_state_map 用它来决定 `state_set_by_group` 收哪些参数：
  for p in action:                       ← action = ACTION_STATE_PARAMS[model]
      if c and abs(c['end']) > 0.5: ...

⇒ 后果：`state_set_by_group` 全库只有 **2 条**，**263/264 模型全空**
⇒ 而前端 `captureActionState` 读 `state_set_by_group` 来建 pin
⇒ 前端 `__actionStatePinsByModel` 对 263 个模型 **永远是空的**
⇒ `state_sets`（我新导的真源数据）也没被用上
```

## 目标里的原话
```
「阶段3 三处硬编码改规则（CONST_SKIP_PARAMS 改「玩家可控开关类」规则修T1、
  COSTUME_FOLLOW 改驱动集交集规则）」
⇒ 本条是第三处同类：`ACTION_STATE_PARAMS` 手写清单 ⇒ 改成**真源规则**
```

## 新规则（不写任何模型名）
```
某参数 p 属于「动作状态参数」⟺ 真源里它满足**任一**：
  ① 有 `listener_data.change`（真源显式状态转移表）—— 这是最权威的
  ② 在 motion3 曲线里存在**非零末值**的组（推断兜底，原逻辑）
⇒ ① 直接从 ship_l2d.json 扫出来，② 保留原有曲线末值逻辑
```

## 判据（必须有区分力）
```
修复前：state_set_by_group 全库 **2 条**、263 模型空
修复后：应从 ① 得到全库 state_sets 覆盖的所有 (组,参数)
       自测：ougen_8 仍必须有 touch_idle11/touch_idle12 两条（与旧值一致）
             且 lafeiii_3 必须从 0 条变成 >0 条（它有 17 组 state_sets）
```
"""
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
SCRIPT = os.path.join(ROOT, 'scripts', 'build_motion_chain_map.py')

OLD_FUNC = '''def build_state_map(model, full_by_group):'''

NEW_PREAMBLE = '''def load_true_state_params(model):
    """从真源 `ship_l2d.json` 扫出「有 listener_data.change 的参数字集」。

    ## 为什么要它（§349：消灭最后一个硬编码）
    ```
    原来是 `ACTION_STATE_PARAMS = {'ougen_8': {...}}` —— **手写、只覆盖 1 个模型**
    ⇒ `state_set_by_group` 全库只有 2 条、263/264 模型空
    ⇒ 前端 `captureActionState` 读它 ⇒ 那 263 个模型的 action pin 永远是空的
    ```
    ## 规则（不写任何模型名）
    ```
    参数 p 属于「动作状态参数」⟺ 真源里**至少有一行** listener_data.change 命中它
    ⇒ 这是真源显式表态，比"曲线末值非零"的推断权威
    ```
    ⚠️ 与 `state_sets` 一起用：`state_sets` 给出「哪个动作把哪个参数设成多少」，
       本函数只负责「哪些参数算状态参数」（供 restTick 豁免与推断兜底）。
    """
    p = os.path.join(ROOT, "inputs", "azdata", "ship_l2d.json")
    try:
        rows = json.load(open(p, encoding="utf-8"))
    except Exception:
        return set()
    skin_ids = set()
    try:
        sk = json.load(open(os.path.join(ROOT, "inputs", "azdata",
                                         "ship_skin_template.json"), encoding="utf-8"))
        for k, v in sk.items():
            if isinstance(v, dict) and str(v.get("painting") or "") == model:
                try:
                    skin_ids.add(int(k))
                except Exception:
                    pass
    except Exception:
        pass
    out = set()
    for _id, r in rows.items():
        if not isinstance(r, dict):
            continue
        if skin_ids and r.get("ship_skin_id") not in skin_ids:
            continue
        ld = r.get("listener_data")
        if not isinstance(ld, dict):
            continue
        if not isinstance(ld.get("change"), list):
            continue
        pn = r.get("parameter")
        if pn and str(pn) != "empty":
            out.add(str(pn))
    return out


def build_state_map(model, full_by_group):'''


def md5(p):
    import hashlib
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(SCRIPT)
    text = io.open(SCRIPT, encoding='utf-8', newline='').read()
    if 'load_true_state_params' in text:
        print('⊘ 已改')
        return 0

    if OLD_FUNC not in text:
        print('✗ 找不到 build_state_map 定义')
        return 1
    text = text.replace(OLD_FUNC, NEW_PREAMBLE, 1)

    # 把 build_state_map 里 `action = set(ACTION_STATE_PARAMS.get(model) or ())`
    # 改成「真源 + 手写清单」的并集（手写清单保留作为补充，不再唯一定义）
    OLD2 = "    action = set(ACTION_STATE_PARAMS.get(model) or ())"
    NEW2 = ("    # ★ §349：从真源扫（不再只靠手写清单）；手写清单保留作补充（历史行）\n"
            "    action = set(load_true_state_params(model)) | set(ACTION_STATE_PARAMS.get(model) or ())")
    if OLD2 not in text:
        print('✗ 找不到 action = 赋值')
        return 1
    text = text.replace(OLD2, NEW2, 1)

    if md5(SCRIPT) != before:
        print('✗ 写前变了')
        return 2
    io.open(SCRIPT, 'w', encoding='utf-8', newline='').write(text)
    print(f'✅ 已改  md5 {before} → {md5(SCRIPT)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
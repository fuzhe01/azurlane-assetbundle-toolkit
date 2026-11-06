#!/usr/bin/env python3
"""§342 修根因：`build_motion_chain_map.py` **从不导出 `state_sets`**（真源 `listener_data.change`）。

## 缺口链（本轮逐层追到底）
```
① 规格表 B-STATESET-065 实测：ButtHeart1 期望 12、实际 0
② 追前端：`stateSetByGroup` 来自 motion_chain.json 的 `state_set_by_group`
③ 查 motion_chain.json：
     models.ougen_8 有 `state_set_by_group`
       touch_idle11 → ButtHeart1 = **0.0**      ← 这是**曲线末值**
     但**没有 `state_sets` 字段**
④ 查真源 ship_l2d.json：
     id=40303724 ButtHeart1 smooth=3000 revert=-1 type=7
       change = [[2,["touch_idle11"],**12**], [2,["touch_idle24"],0]]   ← 真源说 12
⑤ 查导出脚本 build_motion_chain_map.py：
     只导出 `state_set_by_group`（从 motion3 曲线末值算）
     **完全不导出 `state_sets`（真源 listener_data.change）**
```

**⇒ 所以「期望 12 / 实际 0」不是前端 bug，是**导出层漏了真源数据**。**
**⇒ 前端代码注释（L2345-2352）明明写着「先查 `state_sets`，没命中再退回 `state_set_by_group`」，
   但 `state_sets` 从来没被导出 ⇒ 那段代码的优先级**永远是空的**。**

## 相邻证据（前端的另一处注释）
```
L2407 举例："state_sets":{"touch_drag3":1,"touch_drag5":0}
⇒ 说明这个字段是**设计要有的**，只是没接上
```

## 本改动
```
在 build_state_map / 导出段补 `state_sets`：
  从 inputs/azdata/ship_l2d.json 读该模型的 listener_data.change
  change 格式 [[mode, [动作名...], 值], ...]（mode=2 绝对赋值 / 1 相对累加）
  严格按真源：mode=2 ⇒ 值；mode=1 ⇒ **相对**（标记 rel，不在本版展开）
输出 `state_sets: {动作名: {param: 值}}`
```

## 判据（必须能失败）
```
① 自测：ougen_8 必须导出 ButtHeart1/touch_idle11=12、KissShow/touch_idle12=7
② 对照：`state_set_by_group` 里 touch_idle11 的 ButtHeart1 是 **0.0**（曲线末值）
   ⇒ 两者**不同**，正好证明这是两份不同的数据
③ 若导出后 12 与 7 都命中 ⇒ 修好；若仍缺 ⇒ 我的读取口径错
```
"""
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
SCRIPT = os.path.join(ROOT, 'scripts', 'build_motion_chain_map.py')
SHIP_L2D = os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json')

# 要插入的函数（放在 build_state_map 之后）
FUNC = '''
def build_true_state_sets(model):
    """真源 `listener_data.change` → `{动作名: {参数: 值}}`（**真源原样，不做推断**）。

    ## 为什么需要这个函数（本轮追到的根因）
    ```
    前端 `stateSetByGroup` 从 motion_chain 的 `state_set_by_group` 取
    而那个字段是**曲线末值**（touch_idle11 的 ButtHeart1 = 0.0）
    真源 ship_l2d.json 的 listener_data.change 说的是 **12**
    ⇒ 两个完全不同的数据源，导出层**只导了前者**（曲线末值），漏了真源
    ⇒ 前端注释写着「先查 state_sets，没命中再退 state_set_by_group」
       但 state_sets **从来没被导出** ⇒ 那段优先级永远是空的
    ```

    ## change 格式（真源逐字）
    ```
    listener_data.change = [[mode, [动作名...], 值], ...]
      mode = 2  绝对赋值（值就是目标值）
      mode = 1  相对累加（值为增量）
    ```
    ⚠️ mode=1 标记为 `{"__rel__": 值}`，本版**不展开**（前端需按 clamp(baseline+delta) 处理）。
    """
    p = os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json') if False else SHIP_L2D_PATH
    try:
        rows = json.load(open(p, encoding='utf-8'))
    except Exception:
        return {}, {}
    # 该模型的 skin_id：从 ship_skin_template 的 painting 反查
    skin_ids = set()
    try:
        sk = json.load(open(SKIN_TPL_PATH, encoding='utf-8'))
        for k, v in sk.items():
            if isinstance(v, dict) and str(v.get('painting') or '') == model:
                try:
                    skin_ids.add(int(k))
                except Exception:
                    pass
    except Exception:
        pass
    out = {}
    rel = {}
    for _id, r in rows.items():
        if not isinstance(r, dict):
            continue
        if skin_ids and r.get('ship_skin_id') not in skin_ids:
            continue
        ld = r.get('listener_data')
        if not isinstance(ld, dict):
            continue
        ch = ld.get('change')
        if not isinstance(ch, list):
            continue
        pname = r.get('parameter')
        if not pname or str(pname) == 'empty':
            continue
        for item in ch:
            if not isinstance(item, list) or len(item) < 3:
                continue
            mode, groups, val = item[0], item[1], item[2]
            if not isinstance(groups, list):
                continue
            for g in groups:
                g = str(g)
                if mode == 2:
                    out.setdefault(g, {})[str(pname)] = val
                elif mode == 1:
                    rel.setdefault(g, {})[str(pname)] = val
    return out, rel


'''

def main():
    if not os.path.isfile(SCRIPT):
        print(f'✗ 缺 {SCRIPT}')
        return 1
    text = open(SCRIPT, encoding='utf-8', newline='').read()
    if 'build_true_state_sets' in text:
        print('⊘ 已加')
        return 0

    # 占位符替换：脚本里用 SHIP_L2D_PATH / SKIN_TPL_PATH（需先确认这两个常量存在）
    for name in ('SHIP_L2D_PATH', 'SKIN_TPL_PATH', 'ROOT'):
        if name not in text:
            print(f'⚠️ 脚本里没有 `{name}` 常量，需要改成实际路径引用')
            return 1

    # 插在 `build_state_map` 之后（find `return params, by_group`）
    anchor = 'return params, by_group'
    if anchor not in text:
        print('✗ 找不到 build_state_map 的返回')
        return 1
    idx = text.index(anchor) + len(anchor)
    text = text[:idx] + '\n\n' + FUNC.strip() + text[idx:]
    open(SCRIPT, 'w', encoding='utf-8', newline='').write(text)
    print('✅ 已插入 build_true_state_sets')
    return 0


if __name__ == '__main__':
    sys.exit(main())
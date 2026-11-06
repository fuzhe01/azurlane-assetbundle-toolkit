#!/usr/bin/env python3
"""§342b 给 `build_motion_chain_map.py` 补 `state_sets` 导出（用真实路径常量 `ROOT`）。

## 根因（本轮逐层追到底）
```
规格表实测：ButtHeart1 期望 12、实际 0
查 motion_chain.json：只有 `state_set_by_group`
  touch_idle11 → ButtHeart1 = **0.0**     ← 这是**曲线末值**
真源 ship_l2d.json：id=40303724 的 change = [[2,["touch_idle11"],**12**], ...]
查导出脚本：`build_motion_chain_map.py` **从不导出 `state_sets`**
⇒ 前端注释写着「先查 state_sets，没命中再退 state_set_by_group」，
  但 state_sets 从来没被导出 ⇒ 那段优先级**永远是空的**
```

## 本改动
```
① 新增 `build_true_state_sets(model)`：从 ship_l2d.json 的 listener_data.change 提取
② 在导出段把 `state_sets` 写进 motion_chain.json
③ 自测：ougen_8 必须得到 ButtHeart1/touch_idle11=12、KissShow/touch_idle12=7
```
"""
import io
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
SCRIPT = os.path.join(ROOT, 'scripts', 'build_motion_chain_map.py')

FUNC = [

    '',
    'def build_true_state_sets(model):',
    '    """真源 `listener_data.change` → `{动作名: {参数: 值}}`（**真源原样，不做推断**）。',
    '',
    '    ## 为什么需要（§342 本轮追到的根因）',
    '    ```',
    '    motion_chain 的 `state_set_by_group` 是**曲线末值**',
    '      ougen_8 / touch_idle11 → ButtHeart1 = 0.0',
    '    真源 ship_l2d.json 的 listener_data.change 说的是 **12**',
    '    ⇒ 导出层只导了曲线末值，**漏了真源**',
    '    ⇒ 前端注释写着「先查 state_sets，没命中再退 state_set_by_group」，',
    '       但 state_sets 从来没被导出 ⇒ 那段优先级永远空的',
    '    ```',
    '',
    '    ## change 格式（真源逐字）',
    '    ```',
    '    listener_data.change = [[mode, [动作名...], 值], ...]',
    '      mode = 2  绝对赋值（值就是目标值）',
    '      mode = 1  相对累加（值为增量）⇒ 标记 `{"__rel__": 值}`，本版**不展开**',
    '    ```',
    '    """',
    '    p = os.path.join(ROOT, "inputs", "azdata", "ship_l2d.json")',
    '    try:',
    '        rows = json.load(open(p, encoding="utf-8"))',
    '    except Exception:',
    '        return {}, {}',
    '    # 该模型的 skin_id：从 ship_skin_template 的 painting 反查',
    '    skin_ids = set()',
    '    try:',
    '        sk = json.load(open(os.path.join(ROOT, "inputs", "azdata",',
    '                                             "ship_skin_template.json"), encoding="utf-8"))',
    '        for k, v in sk.items():',
    '            if isinstance(v, dict) and str(v.get("painting") or "") == model:',
    '                try:',
    '                    skin_ids.add(int(k))',
    '                except Exception:',
    '                    pass',
    '    except Exception:',
    '        pass',
    '    out, rel = {}, {}',
    '    for _id, r in rows.items():',
    '        if not isinstance(r, dict):',
    '            continue',
    '        if skin_ids and r.get("ship_skin_id") not in skin_ids:',
    '            continue',
    '        ld = r.get("listener_data")',
    '        if not isinstance(ld, dict):',
    '            continue',
    '        ch = ld.get("change")',
    '        if not isinstance(ch, list):',
    '            continue',
    '        pname = r.get("parameter")',
    '        if not pname or str(pname) == "empty":',
    '            continue',
    '        for item in ch:',
    '            if not isinstance(item, list) or len(item) < 3:',
    '                continue',
    '            mode, groups, val = item[0], item[1], item[2]',
    '            if not isinstance(groups, list):',
    '                continue',
    '            for g in groups:',
    '                g = str(g)',
    '                if mode == 2:',
    '                    out.setdefault(g, {})[str(pname)] = val',
    '                elif mode == 1:',
    '                    rel.setdefault(g, {})[str(pname)] = {"__rel__": val}',
    '    return out, rel',
    '',
]


def main():
    text = io.open(SCRIPT, encoding='utf-8', newline='').read()
    if 'build_true_state_sets' in text:
        print('⊘ 已加函数')
        return 0
    if 'ROOT' not in text:
        print('✗ 脚本里没有 ROOT 常量')
        return 1

    # ① 插入函数（在 build_state_map 的 return 之后）
    anchor = 'return params, by_group'
    if anchor not in text:
        print('✗ 找不到 build_state_map 返回')
        return 1
    idx = text.index(anchor) + len(anchor)
    text = text[:idx] + '\n' + '\n'.join(FUNC) + text[idx:]
    print('  ✅ 已插入 build_true_state_sets')

    # ② 在导出段加 state_sets
    #    找 `'state_set_by_group': state_set_by_group,` 那一行
    EX = "'state_set_by_group': state_set_by_group,"
    if EX not in text:
        print('✗ 找不到导出段')
        return 1
    n = text.count(EX)
    if n < 1:
        print('✗ 导出段 0 次')
        return 1
    text = text.replace(
        EX,
        EX + "\n            'state_sets': true_state_sets,", 1)
    print(f'  ✅ 已加 state_sets 字段（导出段原出现 {n} 次，只改第一处）')

    io.open(SCRIPT, 'w', encoding='utf-8', newline='').write(text)
    print('✅ 脚本已改；**还需要在主流程里调用 build_true_state_sets 并赋值给 true_state_sets**')
    return 0


if __name__ == '__main__':
    sys.exit(main())
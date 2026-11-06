#!/usr/bin/env python3
"""§351 修 §350 的**数据污染**：`skin_ids` 为空时不该「全收」。

## 事故（本轮实测）
```
build_true_state_sets 的过滤：
  skin_ids={}  ← 按 painting==model 反查，匹配不到就是空
  `if skin_ids and r.get('ship_skin_id') not in skin_ids: continue`
  ⇒ **skin_ids 为空时该 if 恒假 ⇒ 不过滤 ⇒ 把全库所有行都收进来**

实测污染：
  lafeiii_3 的 state_sets = **37 条**，含 `Water1/Water2/zppaxz3`（别的模型的参数）
  全库 **51 个模型都是同样的 37 条**
```

## 两条根因
```
① `if x and ...` 的**空集合短路**：空集合本应「什么都不要」，却因为守卫短路变成「全都要」
   ⇒ 判据：凡「按集合过滤」的地方，**空集合必须先显式 return**，不能靠 `if set and ...` 兜
② 模型 key 来源不可靠：
   model = `Output/Live2D/` 的**目录名**
   而 `ship_skin_template` 的 `painting` 未必同名
   实测：`lafeiii_3` 目录存在，但 template 里只有 `lafeiII_3`（两个大写 I）
   ⇒ 按 painting 精确匹配 ⇒ 命中 0 ⇒ skin_ids 空 ⇒ 触发 ①
```

## 修法（不依赖 skin 映射，改用**动作组名反向匹配**）
```
`state_sets` 的键 = 该模型自己的**动作组名**（如 touch_drag3 / touch_idle11）
而 `listener_data.change` 里也是动作组名
⇒ 判据：某行 `change` 里出现的动作组名，**必须至少有一个**出现在本模型的 motion 目录里
⇒ 这样不依赖 skin→model 的命名映射，且天然排除别的模型的行
```

## 判据（必须有区分力，且能证明修复）
```
自测①  `lafeiii_3`（key 在 template 里不存在）⇒ 必须得到 **0 条**（不是 37）
自测②  `ougen_8`（key 完全对得上）⇒ 必须仍有 **3 条**（且内容不变）
自测③  全库「37 条」的模型数必须从 **51 归 0**
自测④  被污染模型的 `state_set_by_group` 里不得出现自己 motion3.json 里没有的参数
```
"""
import hashlib
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
SCRIPT = os.path.join(ROOT, 'scripts', 'build_motion_chain_map.py')

# 新实现：用动作组名反向匹配，不用 skin_ids
NEW_FUNC = '''def build_true_state_sets(model):
    """真源 `listener_data.change` → `{动作名: {参数: 值}}`（**真源原样，不做推断**）。

    ## 为什么需要（§342 追到的根因）
    ```
    motion_chain 的 `state_set_by_group` 是**曲线末值**
    真源 ship_l2d.json 的 listener_data.change 说的是显式目标值
    ⇒ 前端注释写着「先查 state_sets，没命中再退 state_set_by_group」
       但 state_sets 从来没被导出 ⇒ 那段优先级永远空的
    ```

    ## 🔴 2026-11-06（§351）**修 §350 的数据污染**
    ```
    原实现的过滤：skin_ids = 按 painting==model 反查
                 `if skin_ids and r.get('ship_skin_id') not in skin_ids: continue`
    ① **空集合短路**：skin_ids 为空 ⇒ 该 if 恒假 ⇒ 不过滤 ⇒ **全库所有行都收进来**
       ⇒ 实测 lafeiii_3 得到 37 条（含 Water1/zppaxz3 等别的模型的参数），**51 个模型全被污染**
    ② 模型 key 来自 `Output/Live2D/` **目录名**，未必等于 template 的 `painting`
       ⇒ `lafeiii_3` 目录存在但 template 里只有 `lafeiII_3`（两个大写 I）⇒ 命中 0
    ```

    ## 新判据（不依赖 skin 映射）
    ```
    `change` 里出现的动作组名，**必须至少有一个**出现在本模型的 motion 目录里
    ⇒ 用动作组名反向匹配，天然排除别的模型的行
    ⇒ 空集合 ⇒ **显式 return 空**（这是 ① 的修法）
    ```
    """
    p = os.path.join(ROOT, "inputs", "azdata", "ship_l2d.json")
    try:
        rows = json.load(open(p, encoding="utf-8"))
    except Exception:
        return {}, {}
    # 本模型真实存在的动作组（从 motion 目录取；这是**最可靠的本地事实**）
    mdir = os.path.join(LIVE2D_OUT, model, "motion")
    own_groups = set()
    try:
        for fn in os.listdir(mdir):
            if fn.endswith(".motion3.json"):
                own_groups.add(fn[:-len(".motion3.json")])
    except Exception:
        own_groups = set()
    if not own_groups:
        return {}, {}          # ★ 空集合 ⇒ 明确返回空（不能"全收"）

    out, rel = {}, {}
    for _id, r in rows.items():
        if not isinstance(r, dict):
            continue
        ld = r.get("listener_data")
        if not isinstance(ld, dict):
            continue
        ch = ld.get("change")
        if not isinstance(ch, list):
            continue
        pname = r.get("parameter")
        if not pname or str(pname) == "empty":
            continue
        # 先判断这一行的动作组名是否属于本模型
        hit = False
        for item in ch:
            if not isinstance(item, list) or len(item) < 3:
                continue
            groups = item[1] if isinstance(item[1], list) else [item[1]]
            for g in groups:
                if str(g) in own_groups:
                    hit = True
                    break
            if hit:
                break
        if not hit:
            continue           # ★ 这一行属于别的模型
        for item in ch:
            if not isinstance(item, list) or len(item) < 3:
                continue
            mode, groups, val = item[0], item[1], item[2]
            if not isinstance(groups, list):
                groups = [groups]
            for g in groups:
                g = str(g)
                if g not in own_groups:
                    continue   # 只收本模型自己的组
                if mode == 2:
                    out.setdefault(g, {})[str(pname)] = val
                elif mode == 1:
                    rel.setdefault(g, {})[str(pname)] = {"__rel__": val}
    # 注意：本实现需 LIVE2D_OUT，但原函数在模块级已 import 它
    return out, rel
'''


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(SCRIPT)
    text = io.open(SCRIPT, encoding='utf-8', newline='').read()
    if '§351）**修 §350 的数据污染**' in text:
        print('⊘ 已修')
        return 0
    lines = text.split('\n')
    # 找 build_true_state_sets 定义，替换到下一个顶层 def
    si = None
    for i, l in enumerate(lines):
        if l.startswith('def build_true_state_sets('):
            si = i
            break
    if si is None:
        print('✗ 找不到 build_true_state_sets')
        return 1
    ei = None
    for k in range(si + 1, len(lines)):
        if lines[k].startswith('def ') or lines[k].startswith('# ──'):
            ei = k - 1
            break
    if ei is None:
        print('✗ 找不到函数结束')
        return 1
    print(f'替换 L{si+1} ~ L{ei+1}（{ei-si+1} 行）')
    tail = '\r' if lines[si].endswith('\r') else ''
    new = [(s + tail) if s else tail for s in NEW_FUNC.rstrip('\n').split('\n')]
    lines[si:ei + 1] = new

    out = '\n'.join(lines)
    if md5(SCRIPT) != before:
        print('✗ 写前变了')
        return 2
    io.open(SCRIPT, 'w', encoding='utf-8', newline='').write(out)
    print(f'✅ 已修  md5 {before} → {md5(SCRIPT)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
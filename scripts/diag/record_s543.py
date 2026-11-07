#!/usr/bin/env python3
"""S544 改正 S536 的分类依据：`ignore_action` 语义错了，应按「谁写这个参数」。

## 审核的两处纠正（我核实全部成立）
```
① 全库 ignore_action 分布: {0: **187**, 1: **2318**}  ← 我说"只有 1 个"错一个数量级
② 4 行 start_value!=0 的 ignore_action **全是 1**     ← 我说"只有 mingji_2"错

③ ignoreAction 在 lua 里**只在一处**用（live2ddrag.lua L236，startDrag 内）：
      if slot0.ignoreAction and slot0.l2dIsPlaying then return end
   ⇒ 语义 = 「**动作播放期间忽略用户拖拽**」
   ⇒ **与"动作曲线是否写它"完全无关**
   ⇒ 我用它判"动作不该动它" ⇒ **前提错**
```

## 实测 4 行的真实情况（reclassify_init_params.py）
```
qiershazhi_2  dv=**1**     start=1    保持 1  ✅（但 dv 恰好==start ⇒ 假通过）
mingji_2      dv=**0**     start=1    保持 1  ✅（S536 每帧重申生效）
gaoxiong_7    dv=**2**     start=2    保持 2  ✅
wuqi_3        dv=**-180**  start=180  曾变 -180 ❌ ⇒ **S517 的 sp[i]=d 干的**
```

## 真根因（符号翻转的机械解释，审核给的）
```
`_writeDefaults` 里 `sp[i]=d` 无条件执行
⇒ wuqi_3 的 d（moc3 默认值）= **-180**，而 start_value=180
⇒ 存档被对齐到 -180 ⇒ loadParameters 每帧复原 -180 ⇒ **符号翻转**
```

## 我 S533 的结构错误（这是真正让它失效的原因）
```
S533 我加 `}catch(e){...}` 时把 try **提前闭合**了
⇒ 原来在 try 内的 `sp[i]=d` 落到 catch **外面** ⇒ **无条件执行**
⇒ S531/S533 的白名单写了但绕过了
```

## 修法（S543，已实施并验收）
```
把「对齐默认值」并入唯一落点，并带 _initOvParams 白名单：
    if(!_initOvParams.has(_pid543)){ sp[i]=d; savedUpd++; }
⇒ 结果：4/4 全部保持（wuqi_3 = 180 ✅）
```

## 同时改正 S536 的分类依据
```
❌ 旧（错）：ignore_action===true ⇒ 每帧重申
✅ 新（对）：按「谁写这个参数」分类（审核给的）
   ① action_trigger.type===7（DRAG_LISTENER_EVENT）⇒ 组件每帧写 ⇒ 不强求保持
   ② action_trigger==='' + draw_able_name 非空   ⇒ 纯拖拽 ⇒ **应保持**
   ③ kind==='drag'                                ⇒ 同上
   ④ 有 state_sets                                ⇒ 动作显式写 ⇒ 不强求
```
"""
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))

SECTION = '''
## §539-§544. 🔴 S517/S533 的符号翻转真缺陷（wuqi_3 180 → -180）+ `ignore_action` 语义纠正（2026-11-07）

### 一、审核的两处事实纠正（我核实**全部成立**）

```
① 全库 `ignore_action` 分布：{0: **187**, 1: **2318**}
   ⇒ 我说「全库只有 mingji_2/ParamBox 一个 ignore_action」**错了一个数量级**
   （我看的是「ignore_action=1 **且** start_value≠0」这个交集，那确实是 4 行）

② 那 4 行 start_value≠0 的 **`ignore_action` 全是 1**
   ⇒ 我说「只有 mingji_2 是 ignore_action:true」**错**

③ `ignoreAction` 在 lua 里**只在一处**用（`live2ddrag.lua` L236，在 `startDrag` 内）：
   ```lua
   slot0.startDrag = function(slot0, slot1)
       if slot0.ignoreAction and slot0.l2dIsPlaying then
           return            -- 动作播放期间忽略**用户拖拽**
   ```
   ⇒ 语义 = 「**动作播放期间，用户拖它无效**」
   ⇒ **与"动作曲线是否写这个参数"完全无关** ⇒ 我用它判"动作不该动它"**前提错了**
```

### 二、4 行的实测真值（`reclassify_init_params.py`）

```
qiershazhi_2/touch_drag7  dv=**1**     start=1    保持 1   ✅（但 dv 恰好==start ⇒ **假通过**）
mingji_2/ParamBox         dv=**0**     start=1    保持 1   ✅（S536 每帧重申生效）
gaoxiong_7/Touch_drag9    dv=**2**     start=2    保持 2   ✅
wuqi_3/touch_drag7        dv=**-180**  start=180  曾变 **-180**  ❌
```

### 三、🔴 符号翻转的真根因（审核给的机械解释，我实测确认）

```
`wuqi_3/touch_drag7`：range=[-180,**180**]、start_value=**180**（上界）
                     moc3 默认值 dv=**-180**（下界）
⇒ 「180 → -180」是从**最大值跳到最小值** ⇒ 不是拖拽能做到的
⇒ 机械解释：`_writeDefaults` 的 `sp[i]=d` 把存档对齐到 **d = -180**
   ⇒ `loadParameters()` 每帧复原 -180 ⇒ **永久符号翻转**
```

### 四、🔴 我 S533 的结构错误（白名单写了但被绕过）

```
S533 我给 `_writeDefaults` 加诊断时写了：
    ...S531 的白名单逻辑...
    }catch(e){ ... }        ← **try 在这里就提前闭合了**
    const sp=core2._savedParameters;      ← 原来的代码落到 catch 外面
    try{ if(sp&&i<sp.length){ sp[i]=d; ... } }
⇒ 那一行 `sp[i]=d` 变成**无条件执行** ⇒ **绕过了 S531 的白名单**
⇒ 所以"写了白名单仍被抹" —— 不是条件写错，是**结构被我插坏了**
```

**⚠️ 这个错误与 §533 的 TDZ 是同一类：我"加诊断"的补丁破坏了原有结构。
   ⇒ 判据：**插入任何 `}catch(...)` 之前，必须先数该 `try{}` 的配平**。**

### 五、修法（S543，已实施并验收）

```
把「对齐默认值」**并入唯一落点**，并带 `_initOvParams` 白名单：
    if(!_initOvParams.has(_pid543)){ sp[i]=d; savedUpd++; }
⇒ 不再单独写一段 try{...}（消除结构风险）
```

**验收：4/4 全部保持（`wuqi_3` = **180** ✅）**

### 六、同时改正 S536 的分类依据（按审核给的「谁写这个参数」）

```
❌ 旧（依据错）：ignore_action===true ⇒ 每帧重申
✅ 新（正确）：
   ① action_trigger.type===7（DRAG_LISTENER_EVENT）⇒ 组件每帧写 ⇒ **不强求保持**
   ② action_trigger==='' 且 draw_able_name 非空   ⇒ 纯拖拽型 ⇒ **应保持**
   ③ kind==='drag'                                ⇒ 同上 ⇒ **应保持**
   ④ 有 state_sets                                ⇒ 动作显式写 ⇒ **不强求保持**
```

**⚠️ 而 S536 的「每帧重申」机制本身仍然有效**（`mingji_2/ParamBox` 靠它从 0 回到 1），
   只是**分类依据**要从 `ignore_action` 换成语义正确的字段。

### 七、§539/§540 的两个姊妹缺陷（同一轮发现）

```
§539 我第一版按 ignore_action 分类 ⇒ 依据错（本条前半已纠正）

§540 eval 输出里 `model` **恒为 None** —— 输出缺陷，不是执行缺陷
  ⇒ spec 里 252 条 costume_map **全部有 model 字段**
  ⇒ 是 eval 的 `pref` dict **根本没写 model 键**
  ⇒ 我一开始据此误判「eval 查错表」，分析被误导
  ⇒ 已修：pref 加 `model` 与 `trigger`
```

'''
def main():
    target = os.path.join(ROOT, 'docs', 'TROUBLESHOOTING.md')
    with open(target, encoding='utf-8', newline='') as f:
        raw = f.read()
    crlf = '\r\n' in raw
    text = raw.replace('\r\n', '\n')
    if '## §539-§544' in text:
        print('已存在')
        return 0
    text = text.rstrip('\n') + '\n' + SECTION
    if crlf:
        text = text.replace('\n', '\r\n')
    with open(target, 'w', encoding='utf-8', newline='') as f:
        f.write(text)
    print('已追加 §539-§544')
    return 0


if __name__ == '__main__':
    sys.exit(main())
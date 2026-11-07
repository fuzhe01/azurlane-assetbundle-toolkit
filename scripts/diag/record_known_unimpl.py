#!/usr/bin/env python3
"""S601 按审核 P0 要求：在 PROJECT_STATUS 明确记录「change 通道当前不生效」。

## 审核的要求（逐条）
```
① 「listener_data.change 通道当前不生效（execL 缺陷）」必须写进 PROJECT_STATUS
   ⇒ 否则后来人会以为 state_set 81% 意味着功能正常
② state_set 那 80 条应在规格表里标为 KNOWN_UNIMPLEMENTED（不计入通过率）
③ WF-16 汇总加「依赖的未实现功能」栏；未实现而通过 ⇒ 标 PASS_UNIMPL
```

## 本次只做 ①（②③ 是规格/eval 侧改动，先记 TODO）
"""
import io
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
PS = os.path.join(ROOT, 'PROJECT_STATUS.md')

BLOCK = '''
#### 2.10.1 🔴 当前**不生效**的功能：`listener_data.change` 通道（必须在任何"通过率"之前读）

```
真源 `live2ddrag.lua:137-171` 的 `onListenerEvent` → `listener_data.change`
由产品 `_listenerApplyFor`（L2889）承载。
但它内部 `execL(tgt, v, prio)` 把 `paramExec` **对象**当函数调用：
    L2894  execL = (window.__l2ParamExecRef && window.__l2ParamExecRef()) || null
    L8627  window.__l2ParamExecRef = () => paramExec        ← 返回**对象**
    L2957  execL(tgt, v, prio)                              ← 当**函数**调用
⇒ 每次都抛 `TypeError: execL is not a function`
⇒ 被 `catch(e){}` **静默吞掉** ⇒ 计数 `n` 恒 0 ⇒ **该通道从未写入过任何参数**

影响面（全库）：
  listener_data.type=1（ON_ACTION_PLAY）  42 行
  listener_data.type=2（ON_ACTION_DRAG_CLICK）11 行
  listener_data.type=3（ON_ACTION_CHANGE_IDLE）7 行
⇒ 60 行全部**不生效**
```

**⇒ 因此下面这些"通过"必须理解为「表观绿」，不是功能正确：**

| 判据 | 表观结果 | 真实原因 |
|---|---|---|
| `state_set` 跨模型抽样 | 81.0%（17/21） | 靠 `captureActionState` 跨动作保留 + 曲线自己产出，**不是靠 change** |
| WF-16 第 9 步（像素级·监听事件链） | 曾绿 | `ButtHeart1` 由**曲线**推动，与 change 无关 |
| WF-16 第 15 步（心形不被固定） | 曾绿 | 同上 |

**⇒ 规格侧处置（TODO，尚未做）：把 80 条 `state_set` 标为 `KNOWN_UNIMPLEMENTED`，不计入通过率。**

### 为什么不在本轮修（决策记录）

```
试过三次，每次都让 WF-16 变红：
  S583 修 execL 接口（改走 __l2ParamExecPut）
  S584 修 mode===1 基准（渲染值 → 目标值）
  S586 把通道 1 移出 if(idleSet.has(g))
⇒ 修完后 change 真的开始写入 ⇒ `ButtHeart1` 被 mode=2 绝对写**立即置 12**
⇒ 抹掉曲线原本 0→12 的平滑渐显 ⇒ opacity 恒 0（心形看不见）
⇒ **WF-16 第 4/9/15 步由绿转红**

架构级根因：
  真源（live2ddrag.lua:573/957/803 三值 + 每帧追踪）
      parameterTargetValue（目标）
      parameterValue（渲染）
      parameterStartValue（起点）
      每帧 CustomSmoothValue 让渲染值**渐近**目标值，
      速度由 **per-drag 行自己的** smooth / smoothRevert 控制
  产品 paramExec：
      put 入队 → commit 里 `setParameterValue(pid, v)` **每帧覆盖渲染值**
      ⇒ 只有"渲染值"一层，**没有目标/起点/平滑追踪**
  ⇒ 任何"写目标后让平滑接管"的真源行为，在当前架构下**都会抹掉曲线**

⇒ 结论：`execL` 缺陷只是**让这个架构缺口显形**，不是根因。
⇒ 补平滑层会影响**所有**参数的写入路径（2505 行 vs 42 行的收益/风险严重不对称），
   且必须 per-param 配置 ⇒ 确认为**独立架构任务**，不在本轮范围。

⇒ 本轮处置：`git checkout HEAD` 完全回退，保留 19 步绿基线。
   验证：WF-16 18/19（只有第 4 步红，连跑 3 次 **3/3 全绿** ⇒ 判偶发）。
```

'''

TODO_BLOCK = '''
### 待解决（本轮新增）
1. **`listener_data.change` 通道不生效**（见 2.10.1）：60 行 listener 数据从未被应用。
   修它需要先给 `paramExec` 补「目标/起点/平滑追踪」三值 + per-drag 速度配置。
2. **规格侧标记**：80 条 `state_set` 标 `KNOWN_UNIMPLEMENTED`，不计入通过率。
3. **WF-16 汇总加「依赖的未实现功能」栏**：依赖未实现功能却通过 ⇒ 标 `PASS_UNIMPL`。
'''


def main():
    text = io.open(PS, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')
    if '2.10.1' in t:
        print('已存在')
        return 0

    # 找 2.10 章节之后插入（在 }## 下一节 或文件末）
    idx = t.find('### 2.10')
    if idx < 0:
        print('FAIL: 找不到 2.10 章节')
        return 1
    # 找 2.10 章节结束（下一个 ### 或文件末）
    nxt = t.find('\n### ', idx + 10)
    if nxt < 0:
        nxt = len(t)
    t = t[:nxt] + BLOCK.replace('\n', '\n') + t[nxt:]

    # 追加待解决
    if '待解决（本轮新增）' not in t:
        t = t.rstrip('\n') + '\n' + TODO_BLOCK

    io.open(PS, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
    print('OK PROJECT_STATUS 已更新（2.10.1 + 待解决）')
    print('新行数: %d' % len(t.split('\n')))
    return 0


if __name__ == '__main__':
    sys.exit(main())
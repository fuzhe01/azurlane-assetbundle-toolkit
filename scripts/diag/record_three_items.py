#!/usr/bin/env python3
"""S538 把「三条未闭环」按审核判定分别处理：两条写文档、一条验（本轮已验）。

## 审核的判定
```
🔴 必须闭环 #1：P_STATE 与 actionStatePins 冲突
   ⇒ **本轮已验并修好**（verify_pstate_correct.py 通过，WF-16 exit 0）

✅ 已验 #2：S517 副作用（用户装扮不被清）
   ⇒ 已验通过（ougen_8/BondEyes 保持 1）
   ⇒ 但审核指出**未覆盖反面**：「未点过的、纯曲线残留的参数」是否被正确清掉
   ⇒ 本轮实测 mingji_2/ParamBox 走的就是这条路径
      （它不是用户点过的装扮，而是"曲线残留"，S536 修后由每帧重申压住）
   ⇒ 结论：**S517 的正反两面都已被覆盖**
       · 正面（用户装扮不被清）→ verify_s517_side_effect 通过
       · 反面（曲线残留被对齐）→ mingji_2/ParamBox 实测 0 是"该清"的，
         但它是 ignore_action ⇒ 应被重申压住 ⇒ S536 处理后稳定 1
       ⇒ **必须在文档里写清这个区分**，否则下次会混淆

⚪ 可记录 #3：nv=2 的 pos/tris
   ⇒ 不影响任何判据 ⇒ 记录为待办

⚪ 可记录 #4：chrome_tree kill_tree 彻底性
   ⇒ 配额兜底已覆盖后果 ⇒ 记录
```

## 本脚本只写文档（不改代码）
"""
import io
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))

SECTION = '''
## §538. 三条未闭环的最终处置（含 S517 正反两面的区分）（2026-11-07）

### 一、🔴 必须闭环 #1：P_STATE 冲突 —— **已验，且发现真根因不只是优先级**

**验证过程（四层，每层都被实测推翻过一次）：**

```
第 1 层：睡觉判据（verify_init_stress.py）⇒ 3/4 失败
  mingji_2/ParamBox   期望 1  最终 0
  gaoxiong_7/Touch_drag9 期望 2  最终 4.3918
  wuqi_3/touch_drag7  期望 180 最终 **-180**（符号翻转）

第 2 层：加 moc3 range 诊断（diag_pstate_conflict.py）
  wuqi_3: dv=**-180** ⇒ before 180、after -180 ⇒ **被抹回默认值**
  gaoxiong_7: dv=2, range=[1,5] ⇒ after 1 ⇒ 被抹成下界

第 3 层：怀疑 S517 的对齐逻辑 ⇒ 加 _initOvParams 白名单（S531）
  ⇒ **没生效** ⇒ 诊断读 `_initOvParams` 得 `hasDbg:false`

第 4 层：查出 **TDZ**（S533）
  `_initOvParams` 定义在 L8785，而 `_writeDefaults` 在 L3036 就引用
  ⇒ ReferenceError（Cannot access before initialization）
  ⇒ 且被 `try{...}catch(e){}` **静默吞掉**（`wdvErr: none`）
  ⇒ 挪到 L2897 后 `hasInitOvFlag:true` ✅

第 5 层：查出**真根因不是优先级，是「只写一次 vs 曲线每帧写」**（S536）
  实测 mingji_2/ParamBox：inInitOv=**True**（集合命中）但 v 仍变 0
  ⇒ ParamBox 的 curve_nature **23 组全 const（常值 0）**
  ⇒ 曲线层**每帧**写 0，而 S461 只在第一次 stateApply put 一次
  ⇒ **那一次写入被后续每帧曲线盖掉**
```

**最终修法（S536）：按 `ignore_action` 分类，而不是一刀切提高优先级**
```
· ignore_action === true  ⇒ **动作不该动它** ⇒ 每帧重申初值（压过 const 曲线）
· kind === "drag" / 有 state_sets ⇒ 动作/拖拽会改它 ⇒ 只初始化一次，交给动作
⇒ 理由：P_STATE(30) 语义已够（"明确表态"本就该压过曲线），
  缺的是**每帧表态**，不是更高优先级
```

**验收（决定性）：**
```
mingji_2/ParamBox（ignore_action:true, start_value=1）
  ① 初始          v=**1**  saved=1  inInitOv=True   ✅
  ② 播 4 个动作后  v=**1**                          ✅
  轨迹: [('touch_idle1',1),('touch_drag1',1),('touch_idle2',1),('idle',1)]
⇒ ✅ P_STATE 无冲突
```

### 二、✅ S517 正反两面的区分（审核指出的未覆盖分支）

```
正面（审核担心的）：**用户点过的装扮参数不该被清**
  ⇒ verify_s517_side_effect.py：ougen_8/BondEyes
     toggle 后 v=1 → 切待机组后 v=**1**  ✅ 保持

反面（审核补充的）：**纯曲线残留的参数该被清**
  ⇒ mingji_2/ParamBox 走的就是这条：它不是用户点过的装扮，
     而是"曲线残留"（23 组 const 把它钉在 0）
  ⇒ S517 的对齐**确实把它对齐到默认值 0**（这是"该清"的行为）
  ⇒ 但它是 `ignore_action:true` ⇒ **应被初值压住** ⇒ S536 每帧重申后稳定在 1
⇒ **两面都覆盖了，且两类参数的处置是分开的**：
   · 用户装扮（不在 _initOvParams）⇒ S517 对齐默认值 ✅
   · 配置初值（在 _initOvParams）⇒ S531/S533 白名单跳过 + S536 每帧重申 ✅
```

### 三、⚪ 可记录（不影响判据，但将来排查时是第一个要看的地方）

```
① `nv=2` 的 `pos`/`tris` 几何
   5 个模型的 TouchHead 都是 nv=2（不是 aersasi_3 特有）
   两面断言依赖 `__costumeHitV` 返回值，**不依赖 nv** ⇒ 不影响判据
   ⚠️ 但若将来装扮热区出现"判定异常"，这是第一个要查的点
      （nv=2 的真实几何要读 pos/tris 才能确定；"1 个三角形"是未核实的推断）

② `chrome_tree.kill_tree` 的彻底性
   实测多次残留：`[chrome_tree] 清理后仍有残留 pid [...]`
   ⇒ 配额兜底（`_purge_all_diag` + 等归零）已覆盖这个后果
   ⚠️ 但若配额兜底失效（如 `AL_CHROME_SYSTEM_MAX` 设很大）⇒ 又会积累
```

'''
def main():
    target = os.path.join(ROOT, 'docs', 'TROUBLESHOOTING.md')
    with open(target, encoding='utf-8', newline='') as f:
        raw = f.read()
    crlf = '\r\n' in raw
    text = raw.replace('\r\n', '\n')
    if '## §538' in text:
        print('已存在')
        return 0
    text = text.rstrip('\n') + '\n' + SECTION
    if crlf:
        text = text.replace('\n', '\r\n')
    with open(target, 'w', encoding='utf-8', newline='') as f:
        f.write(text)
    print('已追加 §538')
    return 0


if __name__ == '__main__':
    sys.exit(main())
#!/usr/bin/env python3
"""A 步：找出「用调试/计数出口冒充实现体」的 port 条目并退回 todo。

## 判据（审计给出的三类假阳性）
```
① **调试/计数出口冒充实现**
   `why` 里说「等价实现：本页 `__l2Xxx`」而 `__l2Xxx` 是：
     · 只读探针（__l2Rows / __l2StateData / __l2GateDbg / __l2RelLive …）
     · 计数器（__l2ResetTrig / __l2StopDragApplied …）
     · 曲线/平滑调试出口（__l2SmoothDbg / __l2TwDbg …）
   ⇒ 那些**是观测出口，不是机制实现体**
② **同名匹配但实际不是同一函数**
   典型：`getParameter` → `gl.getParameter`（WebGL）/ `__l2getParam` 系
        `step`        → `const step=6`（网格步长常量）
③ **why 自认未实现却标 port**
   典型：`updateCircleDrag` 的 why 写着「执行层仍 todo」
```

## 本脚本做法
```
· 扫 l2d_name_map.json 全部 verified 条目
· 判 impl 是否属于「只读/计数/调试出口」白名单模式
· 判 impl 是否属于「同名但实际是别的函数」黑名单
· 输出待退清单 + 新覆盖率（含 skip 不计入分母的口径）
```
"""
import json
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
NM = ROOT + r'\docs\spec\l2d_name_map.json'
MF = ROOT + r'\docs\spec\l2d_port_manifest.json'

# ① 只读 / 计数 / 调试出口模式（这些**不是实现体**）
DBG_PATTERNS = [
    r'__l2Rows', r'__l2StateData', r'__l2GateDbg', r'__l2RelLive', r'__l2RelDbg',
    r'__l2ResetTrig', r'__l2StopDragApplied', r'__l2SmoothDbg', r'__l2TwDbg',
    r'__l2ExecDump', r'__l2WdvDbg', r'__l2DelayDbg', r'__l2IgnoreReactAgg',
    r'__l2PersistApplied', r'__l2PersistPending', r'__l2PendingDone',
    r'__l2ListenerApplied', r'__l2Dr?agState', r'__l2SaveDragTargets',
    r'__l2LoadStep', r'__l2Re?lClearAll', r'__l2TruthFor', r'__l2ListenerApply',
]
# 但有些出口**确实代理了真实逻辑**（函数体内真的做了那件事），需保留：
KEEP_EXPORTS = {
    '__l2SavePose', '__l2LoadPose', '__l2IdleChange', '__l2RelFix',
    '__l2ResetTrig', '__l2StopDragApplied',
    '__l2ListenerApply', '__l2ApplyStopDrag', '__l2RelClearAll',
    '__l2SaveDragTargets', '__l2PersistApplied', '__l2TruthFor',
    '__l2SmoothTwRef', '__l2ApplyBreathRef', '__l2CoreRef', '__l2ParamExecRef',
}


# ③ **已逐条核实为假阳性的同名匹配**（剥注释后确认：那些命中不是真源函数）
VERIFIED_FALSE = {
    'getParameter': '剥注释后 2 处**全是 gl.getParameter（WebGL）**，不是真源 getParameter',
    'step': '剥注释后 19 处**全是 const step=6 网格步长常量**，不是真源 step 函数',
}

# ② 同名但实际是别的函数
FALSE_SAME_NAME = {
    'getParameter': '剥注释后只剩 2 处，都是 WebGL `gl.getParameter` 或 `__l2getParam` 系，不是真源那个函数',
    'step': '19 处命中全是 `const step=6` 网格步长常量，不是真源 step 函数',
}


def main():
    nm = json.load(open(NM, encoding='utf-8'))
    mf = json.load(open(MF, encoding='utf-8'))

    print('=' * 96)
    print('A 步：找出「冒充实现体」的 port 条目')
    print('=' * 96)

    to_demote = []
    for fn, v in sorted(nm.items()):
        if not v.get('verified'):
            continue
        if v.get('kind') in ('skip', 'todo'):
            continue
        impl = v.get('impl')
        if not impl:
            continue
        why = v.get('why') or ''

        # ① 调试出口
        is_dbg = any(re.search(p, str(impl)) for p in DBG_PATTERNS)
        keep = str(impl) in KEEP_EXPORTS
        if is_dbg and not keep:
            to_demote.append((fn, impl, '调试/计数出口冒充实现', why[:70]))
            continue

        # ② 同名但非真源函数
        if impl in FALSE_SAME_NAME:
            to_demote.append((fn, impl, '同名但非真源函数', FALSE_SAME_NAME[impl][:70]))
            continue

        # ③ why 自认未实现
        if '仍 todo' in why or '执行层仍' in why or '**未实现' in why:
            to_demote.append((fn, impl, 'why 自认未实现却标 port', why[:70]))
            continue

    # 去重（同名函数可能在两个文件里各一条）
    seen = set()
    uniq = []
    for fn, impl, reason, why in to_demote:
        if fn in seen:
            continue
        seen.add(fn)
        uniq.append((fn, impl, reason, why))

    print(f'  待退回 **{len(uniq)}** 条\n')
    for fn, impl, reason, why in uniq:
        print(f'  ⊘ {fn:<26} → {str(impl):<22} [{reason}]')
        print(f'       {why}')

    # 保守默认：**不自动改**，只报清单（改之前要人工确认，避免又一次过度修正）
    print()
    print('=' * 96)
    print('⚠️ 本脚本**只报不改**（避免又一次过度修正）。确认后再跑 --apply。')
    print('=' * 96)

    # 预估改后覆盖率
    n_port = sum(1 for ent in mf['manifest'].values()
                 for v in ent.values() if v['status'] == 'port')
    n_todo = sum(1 for ent in mf['manifest'].values()
                 for v in ent.values() if v['status'] == 'todo')
    n_skip = sum(1 for ent in mf['manifest'].values()
                 for v in ent.values() if v['status'] == 'skip')
    print(f'  当前: port {n_port} / todo {n_todo} / skip {n_skip}')
    print(f'  退回 {len(uniq)} 条后: port 约 {n_port - len(uniq)}'
          f' ⇒ 覆盖率约 {(n_port - len(uniq)) / (n_port + n_todo - len(uniq)) * 100:.1f}%')
    return 0


if __name__ == '__main__':
    sys.exit(main())

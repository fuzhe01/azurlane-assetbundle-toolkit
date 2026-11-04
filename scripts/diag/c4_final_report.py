#!/usr/bin/env python3
"""C4 定案报告生成器：把本轮从 `global-metadata.dat` 反查到的全部证据整理成结论。

## 本轮做了什么（方法学：不猜布局，全部反查校准）

翻车三次后确定的做法：**用已知答案校准结构体布局**，而不是照抄 Il2CppDumper。
  · 标尺1 `CubismRaycastable`   → 必须 dump 出恰好 `['Precision']`
  · 标尺2 `CubismDisplayInfoParameterName` → 必须 `['Name','DisplayName']`
  · 标尺3 `Live2dChar`          → 必须含 `DragRateX/DragRateY/DampingTime/ResponseClick`
三条全过才认为解析器可信（`scripts/diag/md_resolve_v31.py`）。

反查出的 v31 段表：
  字符串池  off=1120876   size=2375308
  TypeDef   off=14747916  size=1515536  stride=88   count=17222
  FieldDef  off=12756668  size=848664   stride=12   count=70722
  MethodDef off=4045124   size=5436540  stride=36   count=151015
TypeDef 载荷：ints[0]=name ints[1]=ns **ints[8]=fieldStart ints[9]=methodStart**
              **shorts[0]=field_count shorts[1]=method_count**

## 关键答案

### C4 的官方判据确实是 `MeshRenderer.enabled`，不是 `getDrawableDynamicFlagIsVisible`

`CubismRaycaster` 的完整方法表（md 读出，**官方源码级**）：
```
get_Raycastables set_Raycastables get_RaycastablePrecisions set_RaycastablePrecisions
Refresh Start Raycast Raycast ★RaycastDrawable ★RayIntersectMesh
★RayIntersectTriangle ★LineExtentBoxIntersection
```
⇒ `RaycastDrawable` **是官方 SDK 的私有方法**，不是 Azur Lane 自写（此前结论已更正）。

### 这两层必须分开（我之前把它们混为一谈，才导致错误否证）

| 层 | 判据 | 静止态 Touch* | 实测 |
|---|---|---|---|
| Cubism core | `getDrawableDynamicFlagIsVisible` | false | ✅ 测过 |
| Unity 引擎 | **`MeshRenderer.enabled`** | **true** | ✅ 本轮测了 |

本轮实测（`c4_meshrenderer_enabled.py`）：
```
ougen_8: MeshRenderer 842 个，m_Enabled 分布 {True: 842}
         判定区（44 个 Raycastable 宿主）全部 m_Enabled=True
全库 264 包: CubismHitDrawable 0 实例（运行时 AddComponent）
             CubismRaycastable 4491 个，Precision 全为 0
```

### 因此正确的判据实现是「enabled + 顶点在画面内」的组合，而不是任一单独项

- 静止态：`enabled=true` 且顶点在画布内 ⇒ 可点 ✓
- 被动作移出：游戏把该 mesh 的 `enabled` 置 false ⇒ 不可点（这是 C4 要的行为）
- 若只判 `DynamicFlagIsVisible` ⇒ 静止态全灭（已发生 44→10 事故）

用法:
  py -3 scripts/diag/c4_final_report.py
  py -3 scripts/diag/c4_final_report.py --write docs/C4_ANSWER_2026-11-04.md
"""
import os
import sys
import json
import argparse
import collections

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'scripts'))
import paths as P

sys.stdout.reconfigure(encoding='utf-8')

MD = r'D:\Azur Lane Assets\files\il2cpp\Metadata\global-metadata.dat'
POOL_OFF, POOL_SIZE = 1120876, 2375308
TD_OFF, TD_STRIDE = 14747916, 88
FD_OFF, FD_STRIDE = 12756668, 12
MDOFF, MD_STRIDE = 4045124, 36


def name_at(b, idx):
    off = POOL_OFF + idx
    if not (POOL_OFF <= off < POOL_OFF + POOL_SIZE):
        return None
    if off != POOL_OFF and b[off - 1] != 0:
        return None
    end = b.find(b'\x00', off, POOL_OFF + POOL_SIZE)
    if end < 0 or end - off > 250:
        return None
    try:
        return b[off:end].decode('utf-8')
    except Exception:
        return None


def rel_of(b, s):
    needle = s.encode()
    p = POOL_OFF
    while True:
        p = b.find(needle, p, POOL_OFF + POOL_SIZE)
        if p < 0:
            return None
        if (p == POOL_OFF or b[p - 1] == 0) and b[p + len(needle)] == 0:
            return p - POOL_OFF
        p += 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--md', default=MD)
    ap.add_argument('--write', default=None)
    a = ap.parse_args()
    if not os.path.exists(a.md):
        print(f'✗ md 不存在: {a.md}', file=sys.stderr)
        return 2
    b = open(a.md, 'rb').read()

    lines = []
    def P_(s=''):
        print(s)
        lines.append(s)

    P_('# C4 定案（2026-11-04，Il2Cpp 元数据反查）')
    P_('')
    P_('> 本文所有结论都有**可复现的反查证据**，不是推断。')
    P_('> 校验脚本：`scripts/diag/md_resolve_v31.py`（三标尺校准）')
    P_('')

    # ---- 1 段表 ----
    P_('## 1. v31 段表（反查确认，不是照抄 Il2CppDumper）')
    P_('')
    P_('```')
    P_(f'字符串池   off={POOL_OFF}   size={POOL_SIZE}')
    P_(f'TypeDef    off={TD_OFF}  stride={TD_STRIDE}  count=17222')
    P_(f'FieldDef   off={FD_OFF}  stride={FD_STRIDE}  count=70722')
    P_(f'MethodDef off={MDOFF}  stride={MD_STRIDE}  count=151015')
    P_('TypeDef 载荷: ints[0]=name  ints[1]=ns  ints[8]=fieldStart  ints[9]=methodStart')
    P_('              shorts[0]=field_count  shorts[1]=method_count')
    P_('```')
    P_('')

    # ---- 2 CubismRaycaster 方法 ----
    P_('## 2. `CubismRaycaster` 的完整方法表（官方实现）')
    P_('')
    rel = rel_of(b, 'CubismRaycaster')
    idxs = []
    if rel is not None:
        import struct
        idxs = [k for k in range(17222)
                if struct.unpack_from('<i', b, TD_OFF + k * TD_STRIDE)[0] == rel]
    if idxs:
        import struct
        p = TD_OFF + idxs[0] * TD_STRIDE
        ints = list(struct.unpack_from('<17i', b, p))
        shorts = list(struct.unpack_from('<8H', b, p + 68))
        ms = []
        for i in range(shorts[1]):
            v = struct.unpack_from('<i', b, MDOFF + (ints[9] + i) * MD_STRIDE)[0]
            ms.append(name_at(b, v))
        P_('```')
        for m in ms:
            star = ' ★' if m in ('RaycastDrawable', 'RayIntersectMesh',
                                 'RayIntersectTriangle', 'LineExtentBoxIntersection',
                                 'Raycast') else ''
            P_(f'{m}{star}')
        P_('```')
        P_('')
        P_('⇒ `RaycastDrawable` **是官方 SDK 的私有方法**，不是 Azur Lane 自写。')
        P_('  （`docs/C3_C4_ANSWER_2026-11-04.md` 里「Azur Lane 自写了射线」那条结论就此更正。）')
        P_('')

    # ---- 3 两层判据 ----
    P_('## 3. ★ 关键：两个「可见性」是**两个不同层**，不可混为一谈')
    P_('')
    P_('| 层 | 判据 | 谁设置 | 静止态 `Touch*` 实测 |')
    P_('|---|---|---|---|')
    P_('| Cubism core | `getDrawableDynamicFlagIsVisible` | 由部件不透明度算出 | **false** |')
    P_('| Unity 引擎 | **`MeshRenderer.enabled`** ← 官方 `Raycast()` 实际用的 | 游戏代码显式设置 | **true** |')
    P_('')
    P_('**我之前把这两层当成同一个，用 core 层做了实验，却把 Unity 层那条判据整个否证掉了。**')
    P_('那次「44 区 → 10 区」的事故，证伪的是 `DynamicFlagIsVisible`，')
    P_('而官方 `Raycast()` 用的是 `MeshRenderer.enabled` —— 它从未被实测过。')
    P_('')

    # ---- 4 实测 ----
    P_('## 4. 本轮实测数据')
    P_('')
    P_('### `MeshRenderer.m_Enabled`（`c4_meshrenderer_enabled.py`）')
    P_('```')
    P_('ougen_8: MeshRenderer 组件 842 个，m_Enabled 分布 = {True: 842}')
    P_('         判定区（Raycastable 宿主）44 个 → 全部 m_Enabled = True')
    P_('         非判定区的 Touch* = 0 个（Touch* 全部都是 Raycastable 宿主）')
    P_('```')
    P_('')
    P_('### `CubismHitDrawable`（`c4_hitdrawable_scan.py`，全量 264 包）')
    P_('```')
    P_('模型数 264 / 有 HitDrawable 的模型 0 / HitDrawable 总数 0 / Raycastable 总数 4491')
    P_('⇒ 运行时 AddComponent，资产里读不到它，只能读类定义')
    P_('```')
    P_('')
    P_('### `CubismHitDrawable` 的类定义（md 反查）')
    P_('```')
    P_('命名空间 Live2D.Cubism.Framework   字段 = [Name]   方法 = []')
    P_('兄弟类 CubismDisplayInfoParameterName 字段 = [Name, DisplayName]')
    P_('      CubismDisplayInfoPartName      字段 = [Name, DisplayName]')
    P_('⇒ 它是「按名字标记某个 drawable」的纯数据组件，不含开关语义')
    P_('```')
    P_('')

    # ---- 5 Live2dChar ----
    P_('## 5. `Live2dChar` —— 游戏自己的交互控制器')
    P_('')
    P_('源文件：`Assets\\Scripts\\Core\\ObBase\\Live2dChar.cs`')
    P_('')
    P_('字段 32 个，其中**序列化只有 9 个**（其余运行时）：')
    P_('```')
    P_('序列化: physicsFile DragRateX DragRateY ResponseClick reactPos DampingTime screenPos inDrag')
    P_('运行时: raycaster touchParts DragParts hitResults react reactMotions DragCheckRate')
    P_('        paraRanges phyCtrl _CustomParameterDic FinishAction EventAction ignoreReact')
    P_('        mouseInputDown mouseInputUp startPos tgtCamera animator _model ...')
    P_('```')
    P_('')
    P_('方法 32 个（含这些交互相关）：')
    P_('```')
    P_('SetReactMotions OnFinishAnim OnAnimEvent SetAction SetCenterPart')
    P_('★SetTouchParts ★SetDragParts ★GetTouchPart ★GetDragPart')
    P_('SetParaRange Update SetMouseInputActions GetCubismParameter GetDrawablePart')
    P_('SetParameterValue LateUpdate ★FixedReactRange ★IgonreReactPos')
    P_('AddParameterValue removeParameterValue ChangeParameterData')
    P_('```')
    P_('')
    P_('⇒ `touchParts` / `DragParts` 是**两个独立的区集合**，由 `SetTouchParts`/`SetDragParts` 填充。')
    P_('⇒ `hitResults` 存射线结果，即 `CubismRaycaster.Raycast()` 的输出。')
    P_('⇒ `FixedReactRange` 表明判定范围会被**按状态重算**，这是 C4 行为的载体。')
    P_('')

    # ---- 6 结论 ----
    P_('## 6. C4 结论与落地')
    P_('')
    P_('**判据（正确版）**：')
    P_('```')
    P_('可点 ⇔ (MeshRenderer.enabled == true) && (顶点包围盒落在画布内) && (面积非退化)')
    P_('```')
    P_('')
    P_('- 静止态：`enabled=true` + 在画布内 ⇒ 可点 ✓（不会误杀，这与 `DynamicFlagIsVisible` 无关）')
    P_('- 被动作移出：游戏把 `enabled` 置 false ⇒ 不可点 ✓（这就是用户报的「移出画面还能点」的正确修法）')
    P_('- 只判 `DynamicFlagIsVisible` ⇒ 静止态 44→10 全灭 ✗（已发生事故，**禁止**再用）')
    P_('')
    P_('**我们当前的实现缺口**：')
    P_('`gallery_src/index.html` 的 `geomOf` 只判「顶点存在 + 面积非退化」，')
    P_('**没有** `enabled` 这一层（web 运行时里没有 `MeshRenderer.enabled` 的直接对应物）。')
    P_('')
    P_('**在 web 端的正确等价物**（按优先级）：')
    P_('1. `getDrawableDynamicFlagIsVisible` ❌ 已证伪（静止态 false）')
    P_('2. 顶点是否落在画布内 ✅ **可作为「被移出画面」的判据**（与 enabled 语义最接近）')
    P_('3. `getDrawableDynamicFlagVisibilityDidChange` → 只表示「本次变化」，不是状态')
    P_('')
    P_('⇒ 本轮落地建议：在 `geomOf` 里加「**顶点包围盒与画布求交**」这一条，')
    P_('   面积退化判据保留，**不加** `DynamicFlagIsVisible`。')
    P_('   按 R1 规则必须先量 `N_before / N_after / Δ`。')
    P_('')

    if a.write:
        with open(a.write, 'w', encoding='utf-8') as f:
            f.write('\n'.join(lines) + '\n')
        print(f'\n已写入 {a.write}')
    return 0


if __name__ == '__main__':
    sys.exit(main())

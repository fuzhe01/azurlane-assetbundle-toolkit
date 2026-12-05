"""更新对账表：本轮修的 3 处 + 状态调整。

## 本轮实证修复
① `checkResetTriggerTime`：常量 `type===8` → `type===3`
   （真源 DRAG_DOWN_ACTION=3；数据 type=3 有 14 行其中 4 行有 last，type=8 全库 1 行无 last
   ⇒ 原判据永不成立，「按住即播型区可连按」在 4 行上完全失效）
② `saveData`：入口守卫 `if(!cfg.param) return false` 降为段级
   （`parameter="empty"` 的 4 行 relation 存档从未生效；实测 save 返回 false）
③ `loadData`：relation 回读三处修复
   · 移到 `if(!raw) return 0` 早退之前（原来永不执行）
   · 避免 `_relStateOf` TDZ（改为挂起 + 延迟消费，与 `__l2ApplyStopDrag` 同族解法）
   · 闭环验证：播种 save=true → 重载 → relKeysN=2 / relLoaded=1 / relErr=None
"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

P = r'D:\azurlane-assetbundle-toolkit\docs\MECHANISM_PARITY.md'
s = io.open(P, encoding='utf-8').read()

UPD = {
    'checkResetTriggerTime': (
        '✅',
        '常量已修：`type===8` → `type===3`（真源 `DRAG_DOWN_ACTION=3`，`DRAG_DOWN_TOUCH=8` 是另一个）。'
        '**数据实证**：全库 type=3 有 14 行（4 行有 last），type=8 仅 1 行且无 last ⇒ '
        '原判据永不成立，「按住即播型区不受 limit_time 限制、可连按」在 4 行上完全失效。'
        '⚠️ 这类「用错常量」按名字搜抓不到（audit_lua_constants 命中的是别处的 type===3），'
        '只能靠逐函数读真源原文比对条件'),
    'resetNextTriggerTime': (
        '✅',
        '`_coolClear`（L5646）+ `__l2ResetTrig`（L17604）双清（`_coolUntil` 与 `_trigLock` 都清）。'
        '真源只清 `nextTriggerTime`，互斥锁由 `setTriggerActionFlag(false)` 单独释放；'
        '本页把两者都放在 `_coolMark` 里置，所以这里都清（否则连按被锁挡住）—— '
        '**有意偏离且已在代码注释说明**；配合 checkResetTriggerTime 修好常量后生效'),
    'saveData': (
        '⚠️',
        '**本轮修了入口守卫**：原 `if(!cfg || !cfg.param) return false;` 把 '
        '`parameter="empty"` 的行全拒掉，而 `TouchDrag11/12/20` 这类有 `relation.xy` 的行正是 empty '
        '⇒ relation 存档（第 ⑤ 段）从未生效（实测 `__l2SaveDragTargets` 返回 false）。'
        '已降为段级守卫（主参数段判 `cfg.param`，relation 段靠自守条件）。'
        '**仍存偏离**：键格式与真源不同（我们用 `draw+param+skinKey`，真源用 `dragId`），'
        '值取 relation 状态 `tgtX/tgtY`（真源 `offsetDragX/Y`）'),
    'loadData': (
        '⚠️',
        '**本轮修了三处**：① relation 回读移到 `if(!raw) return 0` 早退之前（原永不执行）；'
        '② 避开 `_relStateOf` TDZ（改挂起 + 延迟消费，与 `__l2ApplyStopDrag` 同族）；'
        '③ 新增 `__l2ConsumeRelLoad` 消费函数。'
        '**闭环验证通过**：播种 → save=true → 同 Tab 重载 → relKeysN=2 / relLoaded=1 / relErr=None。'
        '**仍存偏离**：键格式与真源不同（见 saveData 行）'),
    'getRelationSaveData': (
        '⚠️',
        '写端/读端**都已具备**且闭环验证通过，但键名与值源与真源不同：'
        '真源 `l2d_relation_<dragId>_<skinId>_<shipId>_drag_x/y`（值 `offsetDragX/Y`）；'
        '我们 `l2d_relation_<draw>_<param>_<skinKey>_<shipId>_drag_x/y`（值 relation `tgtX/tgtY`）。'
        '⇒ 功能等价、跨会话可恢复，但与真源存档不互通'),
}

lines = s.split('\n')
out = []
n = 0
for ln in lines:
    if ln.startswith('| `L'):
        cols = ln.split(' | ')
        if len(cols) >= 7:
            nm = cols[1].strip('`') if len(cols) > 1 else ''
            if nm in UPD:
                st, note = UPD[nm]
                cols[-2] = '`%s`' % st
                cols[-1] = note + ' |'
                out.append(' | '.join(cols))
                n += 1
                continue
    out.append(ln)

io.open(P, 'w', encoding='utf-8', newline='\n').write('\n'.join(out))
print('已更新 %d 行' % n)

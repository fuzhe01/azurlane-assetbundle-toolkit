#!/usr/bin/env python3
"""诊断：delayed 的「触发源动作」条件（真源 l2dPlayActionName == actionTrigger.action）。

## 真源关键一行（`live2ddrag.lua:862-865`）
```lua
if slot0.l2dIsPlaying then
    if slot0.l2dPlayActionName == slot0.actionTrigger.action then
        slot0.relationActive = true          -- ★ 只有「正在播的就是触发源动作」才置位
    end
else
    slot0.relationActive = false
    slot0.relationCountTime = nil
end
```

## 我当前实现的缺陷
`_playing` 时无条件 `_dlActive=true` ⇒ **任何动作都算触发源** ⇒
`feiteliedadi_3` 里 `TouchDrag1` 的 delayed（idle=4）会被 `touch_idle4` 误触发。

## 数据对照
`feiteliedadi_3` 的 delayed 组归属：
```
TouchDrag1 → param=touch_drag1 → action_trigger.action = ?
TouchDrag6 → param=touch_drag6 → action_trigger.action = ?
```
必须查出来，才能知道「播什么动作算触发源」。
"""
import json
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'

src = json.load(open(ROOT + r'\inputs\azdata\ship_l2d.json', encoding='utf-8'))
rows = [v for v in src.values() if isinstance(v, dict)]

print('=' * 90)
print('feiteliedadi_3 的 delayed 组与触发源动作对照')
print('=' * 90)

# 找 feiteliedadi_3 的 ship_skin_id
targets = []
for r in rows:
    rp = r.get('relation_parameter')
    if not rp:
        continue
    lst = rp.get('list') or []
    has104 = any(isinstance(e, dict) and e.get('type') == 104 for e in lst)
    if has104:
        at = r.get('action_trigger') if isinstance(r.get('action_trigger'), dict) else {}
        targets.append({
            'id': r.get('id'),
            'param': r.get('parameter'),
            'draw': r.get('draw_able_name'),
            'action': at.get('action'),
            'type': at.get('type'),
            'fallback_idle': at.get('fallback_idle'),
            'idle': [e.get('idle') for e in lst if isinstance(e, dict) and e.get('type') == 104],
        })

print(f'\n含 type=104 的行: {len(targets)} 条\n')
for t in targets:
    print(f'  id={t["id"]}  draw={t["draw"]!r}  param={t["param"]!r}')
    print(f'    action_trigger.action = {t["action"]!r}   type={t["type"]}  '
          f'fallback_idle={t["fallback_idle"]}')
    print(f'    delayed 的 idle 值: {t["idle"]}')

print('\n' + '=' * 90)
print('【结论】')
print('=' * 90)
acts = sorted({str(t['action']) for t in targets})
print(f'  触发源动作集合: {acts}')
print()
print('  ⇒ 只有当「正在播的动作」== 上面对应的 action 时，才应置 relationActive。')
print('    我当前实现用「任何动作都算」 ⇒ 会把 touch_idle4 误当成触发源。')
